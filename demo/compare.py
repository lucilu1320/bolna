"""Compare each scenario's before and after calls from what was recorded, and write demo/out/COMPARISON.md.

Pace and pauses are measured on the agent's audio as the caller heard it, not read from settings: speech is any
20 ms frame above SPEECH_RMS, a pause is a silent run of at least PAUSE_MIN_MS inside a reply. Word gaps inside a
sentence are shorter than that, so what is counted is the pause between sentences and clauses.
"""

import audioop
import json
import statistics
import wave
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"
FRAME_MS = 20
SPEECH_RMS = 250
PAUSE_MIN_MS = 160
# The short listening clip: from just before the caller's first line to just after the agent's last word, so the
# moment is heard on its own, with the real wait for the reply and the silence after it left as they were.
MOMENT_LEAD_S = 0.5
MOMENT_TAIL_S = 1.5


def _frames(path):
    with wave.open(str(path)) as wav:
        rate = wav.getframerate()
        pcm = wav.readframes(wav.getnframes())
    size = rate * FRAME_MS // 1000 * 2
    return [audioop.rms(pcm[i : i + size], 2) > SPEECH_RMS for i in range(0, len(pcm) - size + 1, size)]


def _reply_shape(voiced, start_s, end_s):
    """Speech seconds, pauses (ms) and audible length of the reply that starts at start_s, before end_s."""
    first, last = int(start_s * 1000 // FRAME_MS), min(len(voiced), int(end_s * 1000 // FRAME_MS))
    spoken = [i for i in range(first, last) if voiced[i]]
    if not spoken:
        return 0.0, [], 0.0
    pauses, run = [], 0
    for i in range(spoken[0], spoken[-1] + 1):
        if voiced[i]:
            if run * FRAME_MS >= PAUSE_MIN_MS:
                pauses.append(run * FRAME_MS)
            run = 0
        else:
            run += 1
    return len(spoken) * FRAME_MS / 1000, pauses, (spoken[-1] + 1 - spoken[0]) * FRAME_MS / 1000


def _replies(report):
    """LLM text per reply, in order: chunks grouped by sequence id, the welcome (-1) left out."""
    replies, order = {}, []
    for chunk in report["llm_chunks"]:
        sequence_id = chunk["sequence_id"]
        if sequence_id in (None, -1):
            continue
        if sequence_id not in replies:
            order.append(sequence_id)
            replies[sequence_id] = {"text": "", "delivery": chunk.get("delivery")}
        replies[sequence_id]["text"] += (" " if replies[sequence_id]["text"] else "") + (chunk["text"] or "").strip()
    return [replies[s] for s in order]


def _dialogue(messages):
    return [f"{m['role']}: {m['content']}" for m in messages if m["role"] in ("user", "assistant")]


def _cuts(report):
    """Clears that cut audio the caller was hearing; the clear Bolna sends as the call ends found nothing playing."""
    return [e for e in report["events"] if e["event"] == "clear" and (e.get("playing") or e["unplayed_ms"] > 0)]


def _turn_rows(report, voiced):
    rows, replies = [], _replies(report)
    turns = report["turns"]
    latencies = report.get("bolna_user_bot_latencies") or []
    for index, turn in enumerate(turns):
        if "first_audio" not in turn:
            continue
        end = turns[index + 1]["started"] if index + 1 < len(turns) else len(voiced) * FRAME_MS / 1000
        clear = [e["t"] for e in _cuts(report) if e["t"] > turn["first_audio"]]
        if clear:
            end = min(end, clear[0])
        _, pauses, audible_s = _reply_shape(voiced, turn["first_audio"], end)
        # Articulation time: the reply as heard, less its pauses; short gaps inside words and sentences count.
        speech_s = audible_s - sum(pauses) / 1000
        reply = replies[index] if index < len(replies) else {"text": "", "delivery": None}
        words = len(reply["text"].split())
        rows.append(
            {
                "caller": turn["caller"],
                "delivery": reply["delivery"] or "none",
                "llm_text": reply["text"],
                "first_audio_s": round(turn["first_audio"] - turn["speech_end"], 2),
                "bolna_latency_s": round(latencies[index]["latency_ms"] / 1000, 2) if index < len(latencies) else None,
                "audible_s": round(audible_s, 2),
                "speech_s": round(speech_s, 2),
                "words": words,
                "wpm": round(words / speech_s * 60) if speech_s and not clear else None,
                "pauses_ms": pauses,
                "cut_by_caller": bool(clear),
            }
        )
    return rows


def _requests(report):
    return [
        f"speed {r['speed']:.2f}{' + instructions' if r['instructions'] else ''}: {r['input']}"
        for r in report["speech_requests"][1:]  # [0] is the welcome
    ]


def _listening_copy(name):
    """before then after in one file, with a second of silence between, for listening back to back."""
    parts = []
    for label in ("before", "after"):
        with wave.open(str(OUT / name / label / "call.wav")) as wav:
            rate, parts = wav.getframerate(), parts + [wav.readframes(wav.getnframes())]
    path = OUT / name / "before_then_after.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(parts[0] + bytes(rate * 2) + parts[1])
    return path


def _moment_span(report, voiced):
    """Seconds (start, end) of the moment: the caller's first line through the agent's last word."""
    turns = report["turns"]
    last_reply = int(turns[-1].get("first_audio", turns[-1]["started"]) * 1000 // FRAME_MS)
    spoken = [i for i in range(last_reply, len(voiced)) if voiced[i]]
    end = (spoken[-1] + 1) * FRAME_MS / 1000 if spoken else len(voiced) * FRAME_MS / 1000
    return max(0.0, turns[0]["started"] - MOMENT_LEAD_S), end + MOMENT_TAIL_S


def _moment_copy(name, sides):
    """The moment alone, before then after, with two seconds of silence between: what to listen to first."""
    parts = []
    for label in ("before", "after"):
        report, _ = sides[label]
        start_s, end_s = _moment_span(report, _frames(OUT / name / label / "agent.wav"))
        with wave.open(str(OUT / name / label / "call.wav")) as wav:
            rate = wav.getframerate()
            wav.setpos(int(start_s * rate))
            parts.append(wav.readframes(int((end_s - start_s) * rate)))
    path = OUT / name / "moment_before_then_after.wav"
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(parts[0] + bytes(rate * 2 * 2) + parts[1])
    return path


def _first_audio_across_runs(name):
    """Per reply and side: the seconds from the caller's last word to the agent's first audio, in every repeated run."""
    times = {}
    paths = OUT.glob(f"runs/*/{name}/*/report.json")
    for path in sorted(paths, key=lambda p: int(p.parent.parent.parent.name)):
        label = path.parent.name
        for index, turn in enumerate(json.loads(path.read_text())["turns"]):
            if "first_audio" in turn:
                times.setdefault((index, label), []).append(round(turn["first_audio"] - turn["speech_end"], 2))
    return times


def _scenario(name):
    sides = {}
    for label in ("before", "after"):
        path = OUT / name / label / "report.json"
        if path.exists():
            report = json.loads(path.read_text())
            sides[label] = (report, _turn_rows(report, _frames(OUT / name / label / "agent.wav")))
    return sides


def _after_user(messages, user_index):
    """The assistant message that answers the user_index-th user message."""
    seen = -1
    for position, message in enumerate(messages):
        if message["role"] == "user":
            seen += 1
            if seen == user_index:
                for reply in messages[position + 1 :]:
                    if reply["role"] == "assistant":
                        return reply["content"]
                    if reply["role"] == "user":
                        return "(none)"
    return "(none)"


def _interrupted_turn(report):
    """The four views of the reply the caller cut into, as the brief asks for them."""
    turn = report["turns"][0]
    cut = next(e for e in _cuts(report) if e["t"] > turn["first_audio"])
    first_reply = [c for c in report["llm_chunks"] if c["sequence_id"] not in (None, -1)]
    sequence_id = first_reply[0]["sequence_id"]
    wrote = " ".join((c["text"] or "").strip() for c in first_reply if c["sequence_id"] == sequence_id)
    started = first_reply[0]["t"]
    sent = [r for r in report["speech_requests"] if started <= r["t"] <= cut["t"]]
    onset = next(e["t"] for e in report["events"] if e["event"] == "barge_in_starts")
    return [
        f"- **LLM wrote:** {wrote}",
        "- **Voice was sent (before the cut):** "
        + " | ".join(
            f"{r['input']} (speed {r['speed']:.2f}{', instructions' if r['instructions'] else ''})" for r in sent
        ),
        (
            f"- **Caller heard:** {cut['t'] - turn['first_audio']:.2f} s of the reply, then cut in; "
            f"{cut['unplayed_ms']} ms of audio already sent was dropped unplayed"
        ),
        (
            f"- **Why that much:** the caller started talking about {onset - turn['first_audio']:.2f} s into the reply; "
            "Bolna credits nothing said after the caller's first word, and a sentence only once it has finished"
        ),
        f"- **History kept:** {_after_user(report['history'], 0)}",
        f"- **Transcript shows:** {_after_user(report['transcript'], 0)}",
    ]


def _section(name, sides):
    lines = [f"## {name}", ""]
    if set(sides) != {"before", "after"}:
        return lines + ["(missing a side)", ""]
    (before, before_rows), (after, after_rows) = sides["before"], sides["after"]
    _listening_copy(name)
    _moment_copy(name, sides)
    lines += [
        (
            f"Listen: `demo/out/{name}/moment_before_then_after.wav` (the moment alone), or the whole calls in "
            f"`demo/out/{name}/before_then_after.wav`"
        ),
        "",
        (
            "| Reply to | | Delivery | First audio after caller stops (harness / bolna) | Reply length | "
            "Pace (words per min, pauses excluded) | Pauses inside the reply (ms) |"
        ),
        "|---|---|---|---|---|---|---|",
    ]
    for b, a in zip(before_rows, after_rows):
        for label, row in (("before", b), ("after", a)):
            pace = row["wpm"] if row["wpm"] is not None else "cut by caller"
            lines.append(
                f"| {row['caller']} | **{label}** | {row['delivery']} | {row['first_audio_s']} s / "
                f"{row['bolna_latency_s']} s | {row['audible_s']} s | {pace} | {row['pauses_ms'] or '-'} |"
            )
    runs = _first_audio_across_runs(name)
    run_count = max((len(times) for times in runs.values()), default=0)
    if run_count > 1:
        lines += [
            "",
            (
                f"First audio after the caller stops, across {run_count} runs (harness, seconds): it varies run to "
                "run, mostly with how fast the LLM starts."
            ),
            "",
            "| Reply | Before: median (runs) | After: median (runs) |",
            "|---|---|---|",
        ]
        for index in sorted({i for i, _ in runs}):
            cells = [
                f"{statistics.median(runs[(index, label)])} ({', '.join(map(str, runs[(index, label)]))})"
                if (index, label) in runs
                else "-"
                for label in ("before", "after")
            ]
            lines.append(f"| {index + 1} | {cells[0]} | {cells[1]} |")
    if name == "interrupted":
        for label, report in (("before", before), ("after", after)):
            lines += ["", f"The interrupted reply, {label}:", ""] + _interrupted_turn(report)
    lines += ["", "What the LLM wrote, per reply:", ""]
    for b, a in zip(before_rows, after_rows):
        lines += [f"- before: {b['llm_text']}", f"- after: {a['llm_text']}"]
    lines += ["", "What the voice was asked for (after the welcome):", ""]
    lines += ["- before:"] + [f"  - {r}" for r in _requests(before)]
    lines += ["- after:"] + [f"  - {r}" for r in _requests(after)]
    lines += ["", "History the LLM sees next / transcript, after:", ""]
    lines += [f"- history: `{h}`" for h in _dialogue(after["history"])]
    lines += [f"- transcript: `{t}`" for t in _dialogue(after["transcript"])]
    lines += ["", "History / transcript, before:", ""]
    lines += [f"- history: `{h}`" for h in _dialogue(before["history"])]
    lines += [f"- transcript: `{t}`" for t in _dialogue(before["transcript"])]
    return lines + [""]


def main():
    lines = ["# Before / after, measured on the recorded calls", "", __doc__.strip(), ""]
    for name in ("loan", "driving", "routine", "interrupted"):
        lines += _section(name, _scenario(name))
    (OUT / "COMPARISON.md").write_text("\n".join(lines))
    print(OUT / "COMPARISON.md")


if __name__ == "__main__":
    main()
