"""A caller short of time gets a short answer, not just the usual answer spoken faster.

The brisk profile carries a one-line hint for the LLM. It rides on this request only, in front of the caller's latest
turn: history, the transcript and the next turn's request never see it, and no other delivery adds anything.
"""

import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from bolna.agent_manager.task_manager import TaskManager
from bolna.helpers.delivery import BRISK, DELIVERY_META_KEY, GENTLE, PROFILES, with_delivery_hint
from bolna.llms.types import FunctionCallPayload, LatencyData, LLMStreamChunk

MOD = "bolna.agent_manager.task_manager"
SYSTEM = {"role": "system", "content": "You are a loan reminder agent."}
WELCOME = {"role": "assistant", "content": "Hi, this is a reminder about your EMI."}
CALLER = {"role": "user", "content": "I'm driving, make it quick"}


def test_brisk_puts_its_hint_in_front_of_the_callers_latest_turn():
    sent = with_delivery_hint([SYSTEM, WELCOME, CALLER], BRISK)
    assert sent[:2] == [SYSTEM, WELCOME]
    assert sent[2]["content"] == f"[{PROFILES[BRISK].llm_hint}]\n{CALLER['content']}"


def test_the_hint_leaves_the_messages_it_was_given_untouched():
    messages = [SYSTEM, WELCOME, CALLER]
    with_delivery_hint(messages, BRISK)
    assert messages == [SYSTEM, WELCOME, {"role": "user", "content": "I'm driving, make it quick"}]


def test_only_the_latest_caller_turn_gets_the_hint():
    earlier = {"role": "user", "content": "Hello?"}
    sent = with_delivery_hint([SYSTEM, earlier, WELCOME, CALLER], BRISK)
    assert sent[1] == earlier
    assert sent[3]["content"].endswith(CALLER["content"]) and sent[3] != CALLER


def test_a_tool_round_after_the_callers_turn_is_kept_as_it_was():
    tool_call = {"role": "assistant", "content": None, "tool_calls": [{"id": "t1", "type": "function"}]}
    tool_result = {"role": "tool", "tool_call_id": "t1", "content": "due on the 15th"}
    sent = with_delivery_hint([SYSTEM, CALLER, tool_call, tool_result], BRISK)
    assert sent[2:] == [tool_call, tool_result]
    assert sent[1]["content"].startswith("[")


def test_gentle_and_no_delivery_send_the_request_unchanged():
    messages = [SYSTEM, WELCOME, CALLER]
    assert with_delivery_hint(messages, GENTLE) is messages
    assert with_delivery_hint(messages, None) is messages


def test_a_request_without_a_text_caller_turn_is_unchanged():
    messages = [SYSTEM, WELCOME]
    assert with_delivery_hint(messages, BRISK) is messages


# --- inside the real LLM turn ---------------------------------------------------------------------------------------


async def _generate_reply(delivery, agent_type="simple_llm_agent"):
    """Run one LLM turn through TaskManager and return (what the LLM was sent, what history was handed)."""
    tm = TaskManager.__new__(TaskManager)
    tm.task_config = {"tools_config": {"llm_agent": {"agent_type": agent_type}}}
    tm.turn_based_conversation = False
    tm.conversation_ended = False
    tm.hangup_triggered = False
    tm.language = "en"
    tm.run_id = "run-1"
    tm.function_call_in_flight = False
    tm.llm_latencies = SimpleNamespace(turn_latencies=[])
    tm._stamp_llm_latency_dict = MagicMock()
    tm.tools = {"input": MagicMock(reset_response_heard_by_user=MagicMock())}
    tm.graph_node = lambda: None
    tm._inject_language_instruction = lambda messages: messages
    tm.prompt_transcript_due = lambda speculative=False: False
    tm._TaskManager__store_into_history = MagicMock()
    tm._commit_staged_assistant_history = MagicMock()
    tm._TaskManager__execute_function_call = AsyncMock()

    sent = []

    async def generate(messages, synthesize, meta_info):
        sent.extend(messages)
        payload = FunctionCallPayload(
            called_fun="lookup_due_date", tool_call_id="tc1", model_response=[], textual_response="One moment."
        )
        yield LLMStreamChunk(
            data=payload,
            is_function_call=True,
            function_name="lookup_due_date",
            end_of_stream=True,
            latency=LatencyData(sequence_id=1, first_token_latency_ms=120.0),
        )

    tm.tools["llm_agent"] = MagicMock(generate=generate)
    meta_info = {"llm_start_time": time.time(), "sequence_id": 1, "turn_id": 1}
    if delivery:
        meta_info[DELIVERY_META_KEY] = delivery
    history = [dict(SYSTEM), dict(WELCOME), dict(CALLER)]
    with patch(f"{MOD}.convert_to_request_log"):
        await TaskManager._TaskManager__do_llm_generation_impl(tm, history, meta_info, "synthesizer")
    stored = tm._TaskManager__store_into_history.call_args.args[1]
    return sent, stored


async def test_a_brisk_turn_sends_the_hint_to_the_llm():
    sent, _ = await _generate_reply(BRISK)
    assert sent[-1]["content"] == f"[{PROFILES[BRISK].llm_hint}]\n{CALLER['content']}"


async def test_the_hint_never_reaches_history():
    _, stored = await _generate_reply(BRISK)
    assert all(PROFILES[BRISK].llm_hint not in (m.get("content") or "") for m in stored)
    assert stored[2]["content"] == CALLER["content"]


async def test_an_ordinary_turn_sends_the_llm_exactly_what_it_sent_before():
    sent, _ = await _generate_reply(None)
    assert sent == [SYSTEM, WELCOME, CALLER]


async def test_agents_that_build_their_own_request_get_no_hint():
    # They search their knowledge base and route on the caller's last turn as given: a hint in it would be searched.
    for agent_type in ("knowledgebase_agent", "graph_agent"):
        sent, _ = await _generate_reply(BRISK, agent_type=agent_type)
        assert sent == [SYSTEM, WELCOME, CALLER]
