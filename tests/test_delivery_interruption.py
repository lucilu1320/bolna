"""A barge-in on a gentle reply keeps in history only what the caller heard, its longer pauses included.

The profile's pauses are real silence in the audio sent, so the marks the phone line records carry their time and
the playback estimate counts them, with no change to sync_history. A gentle reply's second sentence ends later than
today's, so a barge-in that today lands after it now lands inside it, and that sentence must not be credited.
Runs the real chain: synthesizer -> Twilio output handler -> mark store -> sync_history.
"""

import json
from unittest.mock import AsyncMock

import httpx
import pytest
from openai import DefaultAsyncHttpxClient

from bolna.agent_manager.task_manager import TaskManager
from bolna.helpers.conversation_history import ConversationHistory
from bolna.helpers.delivery import DELIVERY_META_KEY, GENTLE
from bolna.helpers.mark_event_meta_data import MarkEventMetaData
from bolna.output_handlers.telephony_providers.twilio import TwilioOutputHandler
from bolna.providers import SUPPORTED_SYNTHESIZER_MODELS

# 500 ms of speech-level 16-bit PCM at the server's 24 kHz.
_SPEECH = bytes([0, 0x10]) * 240 * 50
_SENT_AT = 100.0
LOAN_PIECES = ["I'm really sorry to", "hear that. There's no", "pressure to sort it out today."]
FIRST, SECOND = "I'm really sorry to hear that.", "There's no pressure to sort it out today."


class _Sequences:
    def is_sequence_id_in_current_ids(self, sequence_id):
        return sequence_id == 1


class _Socket:
    def __init__(self):
        self.sent = []

    async def send_text(self, message):
        self.sent.append(json.loads(message))


class _Input:
    last_heard_turn_id = None
    last_heard_response_uid = None
    response_heard_by_user = ""
    response_heard_by_response = {}
    response_heard_by_turn = {}

    def get_current_mark_started_time(self):
        return 0.0


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "platform-openai-key")
    # Every packet leaves at once, as a reply streams far ahead of playback; the barge-in clock counts from here.
    monkeypatch.setattr("bolna.output_handlers.telephony.time.time", lambda: _SENT_AT)


def _phone_tts(monkeypatch):
    def server(request):
        if request.method == "GET":
            return httpx.Response(404)

        async def body():
            yield _SPEECH

        return httpx.Response(200, content=body())

    monkeypatch.setattr("bolna.synthesizer.openai_synthesizer.validate_outbound_url", AsyncMock())
    monkeypatch.setattr(
        "bolna.synthesizer.openai_synthesizer.DefaultAsyncHttpxClient",
        lambda **k: DefaultAsyncHttpxClient(**{**k, "transport": httpx.MockTransport(server)}),
    )
    return SUPPORTED_SYNTHESIZER_MODELS["custom"](
        voice="coral",
        model="gpt-4o-mini-tts",
        synthesizer_base_url="https://tts.example.com/v1",
        synthesizer_key="key",
        response_format="pcm",
        sampling_rate=8000,
        use_mulaw=True,
        task_manager_instance=_Sequences(),
    )


async def _reply_sent_to_the_phone(monkeypatch, delivery):
    """The loan reply streamed in pieces, synthesized, and sent down a Twilio line; returns the line and its marks."""
    synth = _phone_tts(monkeypatch)
    for index, piece in enumerate(LOAN_PIECES):
        meta_info = {
            "sequence_id": 1,
            "turn_id": 8,
            "response_uid": "r8",
            "type": "audio",
            "end_of_llm_stream": index == len(LOAN_PIECES) - 1,
        }
        if delivery:
            meta_info[DELIVERY_META_KEY] = delivery
        await synth.push({"data": piece, "meta_info": meta_info})
    marks = MarkEventMetaData()
    phone = TwilioOutputHandler(websocket=_Socket(), mark_event_meta_data=marks)
    await phone.set_stream_sid("stream-1")
    async for packet in synth.generate():
        await phone.handle(packet)
        if packet["meta_info"].get("end_of_synthesizer_stream"):
            return phone, marks


def _call_with_the_reply_in_history(marks):
    history = ConversationHistory()
    history.append_user("I lost my job last month. I can't pay this week.")
    history.append_assistant(f"{FIRST} {SECOND}", turn_id=8, response_uid="r8")
    tm = TaskManager.__new__(TaskManager)
    tm.conversation_history = history
    tm.tools = {"input": _Input()}
    tm.mark_event_meta_data = marks
    tm._turn_msg_map = {}
    tm._last_spoken_assistant = None
    tm._pending_assistant_history = {}
    return tm, history


async def _history_after_barge_in(monkeypatch, delivery, seconds_in):
    phone, marks = await _reply_sent_to_the_phone(monkeypatch, delivery)
    tm, history = _call_with_the_reply_in_history(marks)
    # The order __cleanup_downstream_tasks uses: the line is cleared, then history is synced from the cleared marks.
    await phone.handle_interruption()
    await tm.sync_history(
        marks.fetch_cleared_mark_event_data().items(),
        _SENT_AT + seconds_in,
        extend_with_playback_estimate=True,
    )
    return [m["content"] for m in history.messages if m["role"] == "assistant"]


async def test_a_barge_in_near_the_end_of_the_second_sentence_credits_only_the_first(monkeypatch):
    # 1.45 s in: today the second sentence (0.8 s to 1.3 s) has played; with the gentle pause it runs to 1.65 s.
    assert await _history_after_barge_in(monkeypatch, GENTLE, 1.45) == [FIRST]


async def test_a_barge_in_inside_the_gentle_pause_credits_the_sentence_before_it(monkeypatch):
    # 0.9 s in: the first sentence ended at 0.5 s and the gentle pause after it is still playing.
    assert await _history_after_barge_in(monkeypatch, GENTLE, 0.9) == [FIRST]


async def test_after_the_whole_gentle_reply_played_all_of_it_is_kept(monkeypatch):
    assert await _history_after_barge_in(monkeypatch, GENTLE, 2.0) == [f"{FIRST} {SECOND}"]


async def test_a_reply_without_a_profile_is_credited_as_today(monkeypatch):
    # The same barge-in on today's delivery: the second sentence had finished, so it is kept.
    assert await _history_after_barge_in(monkeypatch, None, 1.45) == [f"{FIRST} {SECOND}"]
