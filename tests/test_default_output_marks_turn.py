"""A barge-in on a reply sent through the default (web) output handler keeps in history only what was heard.

The default handler recorded its marks without the reply's turn_id and response_uid. sync_history picks the reply to
trim by those ids, so it found no marks for the turn and left the whole reply in history: the next turn's LLM believed
the caller had heard sentences that were cut. The telephony handler records them; the default one now does too.
Runs the real chain: synthesizer -> default output handler -> mark store -> sync_history.
"""

from unittest.mock import AsyncMock

import httpx
import pytest
from openai import DefaultAsyncHttpxClient

from bolna.agent_manager.task_manager import TaskManager
from bolna.helpers.conversation_history import ConversationHistory
from bolna.helpers.mark_event_meta_data import MarkEventMetaData
from bolna.output_handlers.default import DefaultOutputHandler
from bolna.providers import SUPPORTED_SYNTHESIZER_MODELS

# 500 ms of speech-level 16-bit PCM at 24 kHz per sentence; between sentences the default 300 ms pause.
_SPEECH = bytes([0, 0x10]) * 240 * 50
_SENT_AT = 100.0
PIECES = ["Your EMI of 8,500 rupees", "is due on the 15th. Would you like", "to pay by UPI?"]
FIRST, SECOND = "Your EMI of 8,500 rupees is due on the 15th.", "Would you like to pay by UPI?"


class _Sequences:
    def is_sequence_id_in_current_ids(self, sequence_id):
        return sequence_id == 1


class _Browser:
    async def send_text(self, message):
        pass

    async def send_json(self, message):
        pass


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
    monkeypatch.setenv("OPENAI_API_KEY", "unused")
    monkeypatch.setattr("bolna.output_handlers.default.time.time", lambda: _SENT_AT)


def _tts(monkeypatch):
    def server(request):
        async def body():
            yield _SPEECH

        return httpx.Response(200, content=body())

    monkeypatch.setattr("bolna.synthesizer.openai_synthesizer.validate_outbound_url", AsyncMock())
    monkeypatch.setattr(
        "bolna.synthesizer.openai_synthesizer.DefaultAsyncHttpxClient",
        lambda **k: DefaultAsyncHttpxClient(**{**k, "transport": httpx.MockTransport(server)}),
    )
    return SUPPORTED_SYNTHESIZER_MODELS["custom"](
        voice="af_heart",
        model="kokoro",
        synthesizer_base_url="https://tts.example.com/v1",
        synthesizer_key="key",
        response_format="pcm",
        sampling_rate=24000,
        task_manager_instance=_Sequences(),
    )


async def _reply_sent_to_the_browser(monkeypatch):
    synth = _tts(monkeypatch)
    for index, piece in enumerate(PIECES):
        meta_info = {
            "sequence_id": 1,
            "turn_id": 8,
            "response_uid": "r8",
            "type": "audio",
            "end_of_llm_stream": index == len(PIECES) - 1,
        }
        await synth.push({"data": piece, "meta_info": meta_info})
    marks = MarkEventMetaData()
    browser = DefaultOutputHandler(
        websocket=_Browser(), is_web_based_call=True, mark_event_meta_data=marks, sampling_rate=24000
    )
    async for packet in synth.generate():
        await browser.handle(packet)
        if packet["meta_info"].get("end_of_synthesizer_stream"):
            return browser, marks


async def _history_after_barge_in(monkeypatch, seconds_in):
    browser, marks = await _reply_sent_to_the_browser(monkeypatch)
    history = ConversationHistory()
    history.append_user("What do I owe?")
    history.append_assistant(f"{FIRST} {SECOND}", turn_id=8, response_uid="r8")
    tm = TaskManager.__new__(TaskManager)
    tm.conversation_history = history
    tm.tools = {"input": _Input()}
    tm.mark_event_meta_data = marks
    tm._turn_msg_map = {}
    tm._last_spoken_assistant = None
    tm._pending_assistant_history = {}
    # The order __cleanup_downstream_tasks uses: the browser is cleared, then history is synced from those marks.
    await browser.handle_interruption()
    await tm.sync_history(
        marks.fetch_cleared_mark_event_data().items(), _SENT_AT + seconds_in, extend_with_playback_estimate=True
    )
    return [m["content"] for m in history.messages if m["role"] == "assistant"]


async def test_the_default_handlers_marks_name_the_reply_they_belong_to(monkeypatch):
    _, marks = await _reply_sent_to_the_browser(monkeypatch)
    content = [m for m in marks.mark_event_meta_data.values() if m.get("type") != "pre_mark_message"]
    assert content and all((m.get("turn_id"), m.get("response_uid")) == (8, "r8") for m in content)


async def test_a_barge_in_after_the_first_sentence_keeps_only_that_sentence(monkeypatch):
    # 0.6 s in: the first sentence (0 to 0.5 s) has played; the second starts at 0.8 s.
    assert await _history_after_barge_in(monkeypatch, 0.6) == [FIRST]


async def test_a_barge_in_after_the_whole_reply_keeps_all_of_it(monkeypatch):
    assert await _history_after_barge_in(monkeypatch, 2.0) == [f"{FIRST} {SECOND}"]
