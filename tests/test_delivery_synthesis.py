"""A reply's delivery profile reaches the OpenAI-compatible PCM stream as pace, pauses and voice instructions.

The profile rides meta_info, so it holds however the reply is cut into pieces: each request is still one finished
sentence, the pause after it comes from the profile, and the first request goes out at the same piece as today.
A reply with no profile is requested exactly as before. Instructions travel in the request only, never as text.
"""

import json
from unittest.mock import AsyncMock

import httpx
import pytest
from openai import DefaultAsyncHttpxClient

from bolna.helpers.delivery import BRISK, DELIVERY_META_KEY, GENTLE, PROFILES
from bolna.providers import SUPPORTED_SYNTHESIZER_MODELS

# 10 ms of speech-level 16-bit audio at 24 kHz; 50 of them make a 500 ms sentence with no silence of its own.
_SPEECH = bytes([0, 0x10]) * 240 * 50
_BYTES_PER_MS = 48


class _Sequences:
    def is_sequence_id_in_current_ids(self, sequence_id):
        return sequence_id == 1


@pytest.fixture(autouse=True)
def _env(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "platform-openai-key")


def _tts(monkeypatch, requests, model="gpt-4o-mini-tts", **kwargs):
    """A PCM speech server that answers every request with the same sentence and records each request body."""

    def server(request):
        if request.method == "GET":
            return httpx.Response(404)
        requests.append(json.loads(request.content))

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
        model=model,
        synthesizer_base_url="https://tts.example.com/v1",
        synthesizer_key="key",
        response_format="pcm",
        sampling_rate=24000,
        task_manager_instance=_Sequences(),
        **kwargs,
    )


async def _speak(synth, pieces, delivery=None):
    """Push a reply cut into pieces, as the LLM streams it, and collect every packet of the turn."""
    for index, piece in enumerate(pieces):
        meta_info = {"sequence_id": 1, "end_of_llm_stream": index == len(pieces) - 1}
        if delivery:
            meta_info[DELIVERY_META_KEY] = delivery
        await synth.push({"data": piece, "meta_info": meta_info})
    packets = []
    async for packet in synth.generate():
        packets.append(packet)
        if packet["meta_info"].get("end_of_synthesizer_stream"):
            return packets


def _closing_pauses_ms(packets):
    """The silence each request's closing packet carries, in ms, for every request but the turn's last."""
    closing = [p for p in packets if p["meta_info"].get("closing_pause_ms") is not None]
    return [len(p["data"]) // _BYTES_PER_MS for p in closing[:-1]]


# The loan reply as the LLM streams it: cut at a space (openai_base rsplit), every cut mid-sentence.
LOAN_PIECES = ["I'm really sorry to", "hear that. There's no", "pressure to sort it out today."]
LOAN_SENTENCES = ["I'm really sorry to hear that.", "There's no pressure to sort it out today."]


async def test_a_reply_without_a_profile_is_requested_as_today(monkeypatch):
    requests = []
    packets = await _speak(_tts(monkeypatch, requests), LOAN_PIECES)
    assert [r["input"] for r in requests] == LOAN_SENTENCES
    assert all(r["speed"] == 1.0 and "instructions" not in r for r in requests)
    assert _closing_pauses_ms(packets) == [300]


async def test_a_gentle_reply_is_slower_softer_and_pauses_longer(monkeypatch):
    requests = []
    packets = await _speak(_tts(monkeypatch, requests), LOAN_PIECES, delivery=GENTLE)
    gentle = PROFILES[GENTLE]
    assert [r["speed"] for r in requests] == [pytest.approx(gentle.speed_factor)] * 2
    assert [r["instructions"] for r in requests] == [gentle.instructions] * 2
    assert _closing_pauses_ms(packets) == [gentle.sentence_pause_ms]


async def test_a_brisk_reply_is_faster_and_pauses_shorter(monkeypatch):
    requests = []
    packets = await _speak(_tts(monkeypatch, requests), LOAN_PIECES, delivery=BRISK)
    brisk = PROFILES[BRISK]
    assert [r["speed"] for r in requests] == [pytest.approx(brisk.speed_factor)] * 2
    assert _closing_pauses_ms(packets) == [brisk.sentence_pause_ms]


async def test_a_clause_pause_follows_the_profile_too(monkeypatch):
    # Past MAX_HELD_CHARACTERS with no sentence end, a request ends at its last clause.
    long_clause = "Your account shows two pending payments from last month, one from this month, "
    pieces = [long_clause + "and a small late fee that we can talk about", "later on."]
    requests = []
    packets = await _speak(_tts(monkeypatch, requests), pieces, delivery=GENTLE)
    assert len(requests) == 2
    assert _closing_pauses_ms(packets) == [PROFILES[GENTLE].clause_pause_ms]


async def test_a_split_reply_is_cut_where_it_is_today_so_the_first_request_is_not_held_back(monkeypatch):
    plain, gentle = [], []
    await _speak(_tts(monkeypatch, plain), LOAN_PIECES)
    await _speak(_tts(monkeypatch, gentle), LOAN_PIECES, delivery=GENTLE)
    assert [r["input"] for r in gentle] == [r["input"] for r in plain] == LOAN_SENTENCES


async def test_no_silence_is_added_before_the_first_word(monkeypatch):
    packets = await _speak(_tts(monkeypatch, []), LOAN_PIECES, delivery=GENTLE)
    assert packets[0]["data"][:_BYTES_PER_MS] == _SPEECH[:_BYTES_PER_MS]


async def test_instructions_are_never_spoken_or_shown(monkeypatch):
    requests = []
    packets = await _speak(_tts(monkeypatch, requests), LOAN_PIECES, delivery=GENTLE)
    spoken = " ".join(r["input"] for r in requests)
    shown = " ".join(p["meta_info"].get("text_synthesized", "") for p in packets)
    for text in (spoken, shown):
        assert "softly" not in text and GENTLE not in text


async def test_a_model_without_instructions_still_gets_the_pace_and_pauses(monkeypatch):
    # OpenAI's tts-1 rejects nothing but ignores instructions; other servers may reject the unknown field.
    requests = []
    packets = await _speak(_tts(monkeypatch, requests, model="tts-1"), LOAN_PIECES, delivery=GENTLE)
    assert all("instructions" not in r for r in requests)
    assert [r["speed"] for r in requests] == [pytest.approx(PROFILES[GENTLE].speed_factor)] * 2
    assert _closing_pauses_ms(packets) == [PROFILES[GENTLE].sentence_pause_ms]


async def test_the_profile_scales_the_configured_speed_within_bounds(monkeypatch):
    requests = []
    await _speak(_tts(monkeypatch, requests, speed=4.0), LOAN_PIECES, delivery=BRISK)
    assert all(r["speed"] == 4.0 for r in requests)


async def test_the_customers_own_extra_body_is_kept(monkeypatch):
    requests = []
    await _speak(_tts(monkeypatch, requests, extra_body={"seed": 7}), LOAN_PIECES, delivery=GENTLE)
    assert all(r["seed"] == 7 and r["instructions"] == PROFILES[GENTLE].instructions for r in requests)
