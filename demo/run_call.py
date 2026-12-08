"""Run one simulated call through the real Bolna pipeline, on its default handlers, and record what the caller hears.

The harness plays the browser's part only, speaking the web-call protocol to Bolna's default input and output
handlers (bolna/input_handlers/default.py, bolna/output_handlers/default.py): an init message, then caller audio as
base64 16-bit PCM at 16 kHz in 20 ms frames, in real time. It plays the agent's audio (16-bit PCM at 24 kHz) on a
real-time clock and sends each mark back only once the audio before it has played. On a "clear" it drops the unplayed
audio and its marks. Bolna's AssistantManager runs unchanged.

Every service is free: the voice is Kokoro (open source, run locally in Docker, via the custom provider), the LLM is Gemma 4 (open weights,
run locally by Ollama), speech-to-text is Deepgram on its free credits.

Observation never steers the call: it records the LLM's text, the speech requests and the final history by wrapping
methods to note their arguments, then calling the originals unchanged.

    BOLNA_ROOT=<checkout to test> python demo/run_call.py <scenario> <label>

Writes demo/out/<scenario>/<label>/: call.wav (both sides, as heard), agent.wav, report.json.
"""

import asyncio
import audioop
import base64
import json
import os
import sys
import time
import wave
from collections import deque
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
ROOT = Path(os.environ.get("BOLNA_ROOT", REPO)).resolve()
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(REPO / ".env")
# The voice is Kokoro, served locally by Docker at KOKORO_URL, reached through Bolna's "custom" voice provider.
KOKORO_URL = "http://localhost:8880/v1"
# The LLM is Gemma 4, served locally by Ollama's OpenAI-compatible endpoint, reached through Bolna's "custom" LLM.
OLLAMA_URL = "http://localhost:11434/v1"
# Bolna's guard refuses private addresses for customer endpoints; its own allowlist lets this demo reach the local
# Kokoro and Ollama. Read when Bolna is imported, so it is set first. Every other address stays guarded.
os.environ["BOLNA_TOOL_URL_HOST_ALLOWLIST"] = "localhost"
# Nothing here may reach a paid service: no OpenAI key is visible to Bolna.
os.environ.pop("OPENAI_API_KEY", None)
os.environ["OPENAI_API_KEY"] = "unused-no-openai-in-this-demo"
# The conversational agent always builds an Azure client for voicemail detection and refuses to start without an
# Azure endpoint. This demo never detects voicemail, so the client is built against a placeholder and never called.
os.environ.setdefault("AZURE_OPENAI_ENDPOINT", "https://unused-placeholder.openai.azure.com")
os.environ.setdefault("AZURE_OPENAI_API_KEY", "unused-placeholder")

import bolna  # noqa: E402
from bolna.agent_manager.assistant_manager import AssistantManager  # noqa: E402
from bolna.agent_manager.task_manager import TaskManager  # noqa: E402
from bolna.synthesizer.openai_synthesizer import OPENAISynthesizer  # noqa: E402
from starlette.websockets import WebSocketDisconnect  # noqa: E402

from scenarios import AGENT_CONFIG, AGENT_PROMPT, SCENARIOS  # noqa: E402

CALLER_RATE, AGENT_RATE = 16000, 24000  # what the browser sends; what Bolna's web output plays
FRAME_S = 0.02
CALLER_FRAME_BYTES = int(CALLER_RATE * FRAME_S) * 2
AGENT_SLICE_BYTES = int(AGENT_RATE * FRAME_S) * 2
# A reply is over once Bolna itself says nothing is playing or on its way, the browser has played everything, and no
# audio has arrived for this long. Silence alone is not enough: a voice stream can stall for seconds mid-reply.
REPLY_DONE_QUIET_S = 0.8
SPEECH_LEVEL = 300  # RMS of a 20 ms caller frame above which it counts as speech


class Line:
    """The web-call websocket Bolna's default handlers talk to, and the browser at its far end."""

    def __init__(self):
        self.t0 = time.monotonic()
        self.inbound = asyncio.Queue()
        self.playout = deque()
        self.agent_track = []  # (seconds into the call, pcm16 at 24 kHz) as played
        self.caller_track = []  # (seconds into the call, pcm16 at 16 kHz) as spoken
        self.events = []
        self.last_audio_in = None
        self.playing = False
        self._cleared = False

    def now(self):
        return time.monotonic() - self.t0

    def note(self, kind, **details):
        self.events.append({"t": round(self.now(), 3), "event": kind, **details})

    async def start(self):
        await self.inbound.put({"type": "init", "meta_data": {"context_data": {}}})

    # ---- the websocket surface Bolna's default handlers use ----
    async def receive_json(self):
        message = await self.inbound.get()
        if message is None:
            raise WebSocketDisconnect(code=1000)
        return message

    async def send_json(self, message):
        kind = message.get("type")
        if kind == "audio" and message.get("data"):
            audio = _pcm(base64.b64decode(message["data"]))
            # A reply's end arrives as a one-byte sentinel, not sound; 16-bit audio is whole samples.
            if len(audio) >= 2:
                self.playout.append(("audio", audio[: len(audio) - len(audio) % 2]))
                self.last_audio_in = self.now()
        elif kind == "clear":
            # A clear while audio plays is a cut-in; one sent as the call ends finds nothing playing.
            unplayed_ms = sum(len(item) for k, item in self.playout if k == "audio") * 1000 // (AGENT_RATE * 2)
            self.note("clear", unplayed_ms=unplayed_ms, playing=self.playing or unplayed_ms > 0)
            self.playout.clear()
            self._cleared = True

    async def send_text(self, text):
        message = json.loads(text)
        if message.get("type") == "mark":
            self.playout.append(("mark", message["name"]))

    async def close(self):
        pass

    # ---- the browser ----
    async def speaker(self):
        """Plays queued audio in real time, 20 ms at a time, so a clear cuts a chunk where it is; sends each mark back
        once the audio before it has played."""
        while True:
            if not self.playout:
                self.playing = False
                await asyncio.sleep(0.005)
                continue
            kind, item = self.playout.popleft()
            if kind == "mark":
                await self.inbound.put({"type": "mark", "name": item})
                continue
            self.playing, self._cleared = True, False
            start = time.monotonic()
            for offset in range(0, len(item), AGENT_SLICE_BYTES):
                if self._cleared:
                    break
                self.agent_track.append((self.now(), item[offset : offset + AGENT_SLICE_BYTES]))
                due = start + (offset + AGENT_SLICE_BYTES) / 2 / AGENT_RATE
                await asyncio.sleep(max(0.0, due - time.monotonic()))

    async def microphone(self, lines):
        """Streams 20 ms caller frames in real time: a queued line when there is one, silence otherwise."""
        silence = bytes(CALLER_FRAME_BYTES)
        due = time.monotonic()
        while True:
            frame = lines.popleft() if lines else silence
            if frame is not silence:
                self.caller_track.append((self.now(), frame))
            await self.inbound.put({"type": "audio", "data": base64.b64encode(frame).decode()})
            due += FRAME_S
            await asyncio.sleep(max(0.0, due - time.monotonic()))


def _pcm(audio):
    """Raw PCM; a WAV clip (the welcome can arrive as one) loses its header."""
    if audio[:4] != b"RIFF":
        return audio
    index = audio.find(b"data")
    return audio[index + 8 :] if index >= 0 else audio


def _frames(path):
    """A recorded line as 20 ms frames of 16-bit PCM at 16 kHz."""
    with wave.open(str(path)) as wav:
        assert (wav.getframerate(), wav.getnchannels(), wav.getsampwidth()) == (CALLER_RATE, 1, 2), path
        pcm = wav.readframes(wav.getnframes())
    size = CALLER_FRAME_BYTES
    return [pcm[i : i + size].ljust(size, b"\0") for i in range(0, len(pcm), size)]


def _speech_end_s(frames):
    """Seconds from a line's start to the end of its last spoken frame."""
    voiced = [i for i, frame in enumerate(frames) if audioop.rms(frame, 2) > SPEECH_LEVEL]
    return (voiced[-1] + 1) * FRAME_S if voiced else 0.0


class Call:
    def __init__(self, line, observer):
        self.line = line
        self.observer = observer
        self.mic_queue = deque()
        self.turns = []

    def _bolna_idle(self):
        """Bolna's own view, read only: the welcome has played, no audio is playing, no reply is on its way."""
        tm = self.observer.task_manager
        source = tm.tools.get("input") if tm else None
        return bool(
            source
            and source.welcome_message_played()
            and not source.is_audio_being_played_to_user()
            and not tm.response_in_pipeline
        )

    async def say(self, name):
        frames = _frames(REPO / "demo" / "caller" / name)
        started = self.line.now()
        self.line.note("caller_says", line=name)
        self.mic_queue.extend(frames)
        while self.mic_queue:
            await asyncio.sleep(0.01)
        turn = {"caller": name, "started": round(started, 3), "speech_end": round(started + _speech_end_s(frames), 3)}
        self.turns.append(turn)
        return turn

    async def reply_starts(self, after, timeout=30):
        """Seconds into the call at which agent audio first plays after `after`."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            played = [t for t, _ in self.line.agent_track if t > after]
            if played:
                return played[0]
            await asyncio.sleep(0.01)
        raise TimeoutError("the agent never answered")

    async def reply_done(self, timeout=60):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            quiet_for = self.line.now() - (self.line.last_audio_in or 0)
            line_idle = not self.line.playout and not self.line.playing
            if line_idle and quiet_for > REPLY_DONE_QUIET_S and self._bolna_idle():
                return
            await asyncio.sleep(0.05)
        raise TimeoutError("the agent never stopped")

    async def answer(self, name):
        """Caller says a line; returns when the agent's reply to it has finished playing."""
        turn = await self.say(name)
        turn["first_audio"] = round(await self.reply_starts(turn["speech_end"]), 3)
        await self.reply_done()
        return turn


class Observer:
    """Notes what the LLM wrote, what each speech request asked for, and the TaskManager, without changing them."""

    def __init__(self, clock):
        self.clock = clock
        self.llm_chunks, self.speech_requests, self.task_manager = [], [], None

    def install(self):
        observer = self
        handle_llm_output, speech_request, run = (
            TaskManager._handle_llm_output,
            OPENAISynthesizer._speech_request,
            TaskManager.run,
        )

        async def noted_llm_output(tm, next_step, text_chunk, should_bypass_synth, meta_info, *args, **kwargs):
            observer.llm_chunks.append(
                {
                    "t": round(observer.clock(), 3),
                    "sequence_id": meta_info.get("sequence_id"),
                    "text": text_chunk,
                    "delivery": meta_info.get("delivery"),
                }
            )
            return await handle_llm_output(tm, next_step, text_chunk, should_bypass_synth, meta_info, *args, **kwargs)

        def noted_speech_request(synth, *args, **kwargs):
            request = speech_request(synth, *args, **kwargs)
            extra = request.get("extra_body") or {}
            observer.speech_requests.append(
                {
                    "t": round(observer.clock(), 3),
                    "input": request["input"],
                    "speed": request["speed"],
                    "instructions": extra.get("instructions"),
                }
            )
            return request

        async def noted_run(tm):
            observer.task_manager = tm
            return await run(tm)

        TaskManager._handle_llm_output = noted_llm_output
        OPENAISynthesizer._speech_request = noted_speech_request
        TaskManager.run = noted_run


def _render(tracks, rate, seconds):
    mix = bytearray(int(seconds * rate) * 2 + 4)
    for start, pcm in tracks:
        at = int(start * rate) * 2
        end = min(len(mix), at + len(pcm) - len(pcm) % 2)
        mixed = audioop.add(bytes(mix[at:end]), pcm[: end - at], 2)
        mix[at:end] = mixed
    return bytes(mix)


def _write_wav(path, pcm, rate):
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(pcm)


async def run(scenario_name, label):
    out = REPO / "demo" / "out" / scenario_name / label
    out.mkdir(parents=True, exist_ok=True)
    line = Line()
    observer = Observer(line.now)
    observer.install()
    call = Call(line, observer)
    manager = AssistantManager(
        json.loads(json.dumps(AGENT_CONFIG)),
        line,
        "demo-agent",
        context_data={"recipient_data": {}},
        # The platform injects a custom voice's endpoint per call; the harness does the same.
        synthesizer_base_url=KOKORO_URL,
        # Likewise a custom LLM's endpoint and key; Ollama ignores the key.
        base_url=OLLAMA_URL,
        llm_key="ollama",
        prompt_responses={"task_1": AGENT_PROMPT},
        is_web_based_call=True,
    )

    async def pipeline():
        async for _, task_output in manager.run(local=True):
            return task_output

    pipeline_task = asyncio.create_task(pipeline())
    await line.start()
    phone = [asyncio.create_task(line.speaker()), asyncio.create_task(line.microphone(call.mic_queue))]
    try:
        await call.reply_starts(0.0, timeout=60)  # the welcome
        await call.reply_done()
        await SCENARIOS[scenario_name](call)
        # The history the LLM would see next, taken while the call is live: it is released when the call ends.
        tm = observer.task_manager
        history = [{"role": m.get("role"), "content": m.get("content")} for m in tm.conversation_history.messages]
    finally:
        await line.inbound.put(None)
        try:
            task_output = await asyncio.wait_for(pipeline_task, timeout=30)
        except Exception as e:  # the call output is a bonus; the audio and notes are already captured
            task_output = {"error": repr(e)}
        for task in phone:
            task.cancel()

    seconds = line.now() + 1
    caller_24k = [(t, audioop.ratecv(pcm, 2, 1, CALLER_RATE, AGENT_RATE, None)[0]) for t, pcm in line.caller_track]
    _write_wav(out / "call.wav", _render(line.agent_track + caller_24k, AGENT_RATE, seconds), AGENT_RATE)
    _write_wav(out / "agent.wav", _render(line.agent_track, AGENT_RATE, seconds), AGENT_RATE)
    report = {
        "scenario": scenario_name,
        "label": label,
        "bolna": str(Path(bolna.__file__).parent),
        "turns": call.turns,
        "events": line.events,
        "llm_chunks": observer.llm_chunks,
        "speech_requests": observer.speech_requests,
        "history": history,
        "transcript": [
            {"role": m.get("role"), "content": m.get("content")} for m in (task_output.get("messages") or [])
        ],
        "bolna_user_bot_latencies": (task_output.get("latency_dict") or {}).get("user_bot_latencies"),
        "error": task_output.get("error"),
    }
    (out / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str))
    print(f"{scenario_name}/{label}: bolna from {report['bolna']} -> {out}")


if __name__ == "__main__":
    asyncio.run(run(sys.argv[1], sys.argv[2]))
