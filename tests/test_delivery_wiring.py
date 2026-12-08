"""The call picks each reply's delivery from the caller's final transcript as the LLM turn starts.

It is set on the meta_info the LLM task is handed, so every piece of the reply carries it to the synthesizer, and it
is decided synchronously before the task is created, so the first word waits on nothing new. A reply spoken in a
profile is never stored as, or replayed from, the cached clip of a line spoken plainly.
"""

from unittest.mock import AsyncMock, MagicMock

from bolna.agent_manager.task_manager import TaskManager
from bolna.helpers.delivery import BRISK, DELIVERY_META_KEY, GENTLE


def _call():
    tm = TaskManager.__new__(TaskManager)
    tm.llm_task = None
    tm.last_delivery = None
    tm.interruption_manager = MagicMock()
    tm._spawn_language_switch_decision = MagicMock()
    tm._run_llm_task = AsyncMock()
    return tm


async def _caller_says(tm, words, sequence_id):
    TaskManager.kickoff_llm_generation(tm, words, {"sequence_id": sequence_id})
    await tm.llm_task
    return tm._run_llm_task.call_args.args[0]["meta_info"]


async def test_distress_reaches_the_llm_turn_as_a_gentle_delivery():
    meta_info = await _caller_says(_call(), "I lost my job last month. I can't pay this week.", 1)
    assert meta_info[DELIVERY_META_KEY] == GENTLE


async def test_a_routine_turn_carries_no_delivery_at_all():
    meta_info = await _caller_says(_call(), "What is my EMI amount?", 1)
    assert DELIVERY_META_KEY not in meta_info


async def test_brisk_carries_over_to_the_callers_next_turn():
    tm = _call()
    await _caller_says(tm, "I'm driving, make it quick", 1)
    meta_info = await _caller_says(tm, "Okay, what is the amount?", 2)
    assert meta_info[DELIVERY_META_KEY] == BRISK


async def test_gentle_ends_with_its_reply():
    tm = _call()
    await _caller_says(tm, "I lost my job last month", 1)
    meta_info = await _caller_says(tm, "Okay, please check the date", 2)
    assert DELIVERY_META_KEY not in meta_info


def _cache_slot(meta_info):
    tm = TaskManager.__new__(TaskManager)
    tm.tts_response_cache = MagicMock()
    tm.tts_response_cache.prefix.return_value = "voice/pcm"
    tm.tts_response_cache.object_key.return_value = "voice/pcm/line"
    tm._synth_pushed_sequences = set()
    tm.tools = {"synthesizer": object()}
    tm.fixed_line_voices = {None: "coral"}
    tm._TaskManager__fixed_line_wire_format = lambda: "pcm"
    return TaskManager._TaskManager__reply_cache_slot(tm, "I'm really sorry to hear that.", meta_info)


def test_a_plain_whole_reply_still_uses_the_reply_cache():
    assert _cache_slot({"sequence_id": 4, "end_of_llm_stream": True}) is not None


def test_a_reply_with_a_delivery_never_uses_the_reply_cache():
    meta_info = {"sequence_id": 4, "end_of_llm_stream": True, DELIVERY_META_KEY: GENTLE}
    assert _cache_slot(meta_info) is None
