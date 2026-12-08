"""The demo agent and the calls the harness places to it. Identical for the before and after runs: only the Bolna
checkout under test differs, so any difference in the audio comes from the code.

The prompt asks for kind words in a hard moment on purpose: both runs then say much the same thing, and what is
compared is how it sounds, which is what the task is about.
"""

import asyncio

AGENT_PROMPT = {
    "system_prompt": (
        "You are Priya, a repayment-reminder agent for QuickLoan, on a phone call with a customer about their EMI "
        "of 8,500 rupees due on the 15th. Speak the way a person talks on the phone: plain words, one to three short "
        "sentences per reply, no lists. If the customer is in difficulty, be understanding, do not push for payment "
        "in that reply, and offer to check whether the due date can be moved. If they are busy, keep it short. "
        "Never invent account details."
    )
}

AGENT_CONFIG = {
    "agent_name": "QuickLoan reminder",
    "agent_type": "other",
    "agent_welcome_message": (
        "Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. "
        "Is now a good time to talk?"
    ),
    "tasks": [
        {
            "task_type": "conversation",
            "toolchain": {"execution": "parallel", "pipelines": [["transcriber", "llm", "synthesizer"]]},
            "tools_config": {
                # Bolna's default handlers, as a browser web call uses them; no phone line.
                "input": {"format": "wav", "provider": "default"},
                "output": {"format": "wav", "provider": "default"},
                "transcriber": {
                    "provider": "deepgram",
                    "model": "nova-2",
                    "language": "en",
                    "stream": True,
                    "encoding": "linear16",
                    "sampling_rate": 16000,
                    "endpointing": 400,
                },
                "llm_agent": {
                    "agent_type": "simple_llm_agent",
                    "agent_flow_type": "streaming",
                    # Gemma 4, open weights, run locally by Ollama: free. Its OpenAI-compatible endpoint takes
                    # reasoning_effort "none", which skips the silent thinking that delayed the first word by ~5 s.
                    # The endpoint itself is injected per call, as the platform does (run_call.py: base_url).
                    "llm_config": {
                        "provider": "custom",
                        "model": "gemma4:e4b",
                        "extra_body": {"reasoning_effort": "none"},
                        "temperature": 0,
                        "max_tokens": 150,
                    },
                },
                "synthesizer": {
                    # Bolna's "custom" voice: any OpenAI-compatible server. Its own "bolna" provider gives a server
                    # 5 s to answer, and Kokoro on CPU needs up to ~3.5 s per sentence; "custom" allows 20 s.
                    "provider": "custom",
                    "stream": True,
                    "audio_format": "wav",
                    "buffer_size": 40,
                    # Kokoro, open source, run locally in Docker: free. It takes speed but not voice instructions.
                    "provider_config": {
                        "voice": "af_heart",
                        "model": "kokoro",
                        "response_format": "pcm",
                        "pcm_sample_rate": 24000,
                    },
                },
            },
            # The "are you still there?" nudge is off: it fires while the harness waits between turns and would only
            # add the same noise to both runs.
            "task_config": {
                "hangup_after_silence": 60,
                "optimize_latency": True,
                "incremental_delay": 100,
                "check_if_user_online": False,
            },
        }
    ],
}

# Seconds after the loan reply starts playing at which the caller cuts in: inside its second sentence.
BARGE_IN_AFTER_S = 3.0


async def loan(call):
    await call.answer("01_loan_distress.wav")


async def driving(call):
    await call.answer("02_driving.wav")
    # Brisk should hold: the caller is still driving.
    await call.answer("03_routine.wav")


async def routine(call):
    await call.answer("03_routine.wav")


async def interrupted(call):
    turn = await call.say("01_loan_distress.wav")
    turn["first_audio"] = round(await call.reply_starts(turn["speech_end"]), 3)
    while call.line.now() < turn["first_audio"] + BARGE_IN_AFTER_S:
        await asyncio.sleep(0.01)
    call.line.note("barge_in_starts")
    # Bolna lets a caller cut in only with more than 3 words, so backchannels like "okay" or "hmm" don't stop the
    # agent. "Wait, wait, sorry" alone is 3 and is rightly ignored; this line is the caller's own "wait, wait,
    # sorry" followed by their "okay, what's the amount?" (built from 04 and 03 with ffmpeg).
    await call.answer("05_barge_in_long.wav")


SCENARIOS = {"loan": loan, "driving": driving, "routine": routine, "interrupted": interrupted}
