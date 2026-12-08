"""How much a delivery profile changes the voice, against how much the voice varies on its own.

One call per side cannot tell a small change from the speech model's run-to-run variation: in the recorded calls,
two replies with identical settings differed in pace by about 15%. Here the same sentences are rendered RENDERS times
per profile, with the requests built by the branch's own OPENAISynthesizer._speech_request, so they are exactly what a
call sends. Speech length is measured on the audio with leading and trailing silence cut. The pause after each
sentence is the profile's own silence, added by Bolna, so it is exact and is not measured here.

    python demo/voice_variance.py      -> demo/out/VOICE_VARIANCE.md
"""

import asyncio
import audioop
import os
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(REPO / ".env")
# Bolna guards customer endpoints against private addresses; its own allowlist lets this reach local Kokoro.
os.environ["BOLNA_TOOL_URL_HOST_ALLOWLIST"] = "localhost"

from bolna.helpers.delivery import BRISK, GENTLE, PROFILES  # noqa: E402
from bolna.synthesizer.openai_synthesizer import OPENAISynthesizer  # noqa: E402
from bolna.synthesizer.pcm_shaping import SENTENCE_PAUSE_MS  # noqa: E402

RENDERS = 5
RATE = 24000
FRAME_BYTES = RATE // 50 * 2  # 20 ms
SPEECH_RMS = 300
REPLIES = {
    "loan reply": [
        "I'm really sorry to hear that.",
        "I understand this must be tough for you.",
        "Let me check if we can move your due date to give you some more time.",
    ],
    "driving reply": [
        "No problem, I'll keep it quick.",
        "Just a reminder, your EMI of 8,500 rupees is due on the 15th.",
        "Let me know if you need any help with the payment.",
    ],
}
PROFILE_NAMES = (None, GENTLE, BRISK)


def _speech_seconds(pcm):
    voiced = [
        i
        for i in range(0, len(pcm) - FRAME_BYTES + 1, FRAME_BYTES)
        if audioop.rms(pcm[i : i + FRAME_BYTES], 2) > SPEECH_RMS
    ]
    return (voiced[-1] - voiced[0] + FRAME_BYTES) / 2 / RATE if voiced else 0.0


async def _render(synth, limit, sentence, profile):
    request = synth._speech_request(sentence, "pcm", PROFILES.get(profile))
    async with limit:
        response = await synth.async_client.audio.speech.create(**request)
    return _speech_seconds(response.content)


async def main():
    # Kokoro, served locally by Docker: the free voice this branch uses.
    synth = OPENAISynthesizer(
        voice="af_heart",
        model="kokoro",
        endpoint="http://localhost:8880/v1",
        response_format="pcm",
        synthesizer_key="none",
    )
    synth._endpoint_checked = True
    limit = asyncio.Semaphore(2)  # Kokoro runs on the local CPU
    lines = [f"# The voice alone: same text, rendered {RENDERS} times per profile", "", __doc__.strip(), ""]
    for reply, sentences in REPLIES.items():
        words = sum(len(s.split()) for s in sentences)
        lines += [
            f"## {reply} ({words} words, {len(sentences)} sentences)",
            "",
            (
                "| Profile | Speech only, mean ± sd (s) | Pace, words/min | Pauses Bolna adds between sentences | "
                "Whole reply as heard (s) |"
            ),
            "|---|---|---|---|---|",
        ]
        for profile in PROFILE_NAMES:
            jobs = [_render(synth, limit, s, profile) for _ in range(RENDERS) for s in sentences]
            seconds = await asyncio.gather(*jobs)
            totals = [sum(seconds[i * len(sentences) : (i + 1) * len(sentences)]) for i in range(RENDERS)]
            pause_ms = PROFILES[profile].sentence_pause_ms if profile else SENTENCE_PAUSE_MS
            mean, sd = statistics.mean(totals), statistics.stdev(totals)
            heard = mean + pause_ms * (len(sentences) - 1) / 1000
            lines.append(
                f"| {profile or 'none (today)'} | {mean:.2f} ± {sd:.2f} | {words / mean * 60:.0f} | "
                f"{len(sentences) - 1} × {pause_ms} ms | {heard:.2f} |"
            )
        lines.append("")
    out = REPO / "demo" / "out" / "VOICE_VARIANCE.md"
    out.write_text("\n".join(lines))
    print("\n".join(lines))


if __name__ == "__main__":
    asyncio.run(main())
