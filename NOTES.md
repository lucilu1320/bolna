# NOTES: how the agent sounds when it matters

This runs on Bolna's default input and output handlers, with free services: Kokoro voice and Gemma 4 LLM run locally,
and Deepgram runs on its free credits. The audio is in `demo/out/<scenario>/moment_before_then_after.wav`, and the
interrupted turn is in `INTERRUPTED_TURN.md`.

## The two moments, and why
1. **Loan distress** ("I lost my job last month. I can't pay this week."): slower, with room between sentences.
2. **"I'm driving, make it quick"**: a short answer with no filler, faster, short pauses, still brisk on the next turn.

I picked them because they turn one dial in opposite directions. If the same mechanism makes one reply gentler and
another brisker, and leaves ordinary turns alone, it is choosing *when* to change, not slowing everything down. Both
moments start from what the caller says, so the choice is made before the LLM writes a word, and the first word is not
delayed.

## How it works (inside the real pipeline)
- `helpers/delivery.py`: `pick_delivery()` looks for cues (English, romanized Hinglish, Hindi script) in the caller's
  final transcript. Distress outranks hurry; gentle lasts one reply; brisk lasts the rest of the call.
- `task_manager.kickoff_llm_generation` puts the chosen profile on `meta_info`, which travels with every piece of the
  reply and is never spoken or transcribed. With no profile, requests and timing are exactly as today.
- `openai_synthesizer.py` sets the speed of each sentence and the silence after each sentence and clause: gentle ×0.82
  with 650/250 ms, brisk ×1.25 with 120/40 ms, today ×1.0 with 300/120 ms. Where the reply is cut does not change. The
  pauses are real silence, so Bolna's playback accounting counts them when the caller cuts in.
- Brisk also adds a "short answer, no filler" hint to that one LLM request, never to history or the transcript.
- It is tested the way it runs live. A stub streams the reply in pieces cut mid-sentence, and the tests check each
  profile's speed and pauses on that split reply, that the cut points are unchanged, and that no silence comes before
  the first word. Barge-in tests check that a cut-in mid-reply or inside a gentle pause keeps only the sentences the
  caller heard (`test_delivery_synthesis.py`, `test_delivery_interruption.py`). Without the change, the profile tests
  fail, as do one barge-in test and the default handler's barge-in tests (`test_default_output_marks_turn.py`).
- I also fixed a bug on the way: the default output handler did not tag its audio marks with the reply's `turn_id`, so
  after a barge-in, history kept the whole reply, heard or not (see `INTERRUPTED_TURN.md`).

## Results (my recorded voice, master → branch; listen: `demo/out/<scenario>/moment_before_then_after.wav`)
| Moment | Before → after (detail: `demo/out/COMPARISON.md`) |
|---|---|
| Loan (gentle) | same words; 7.2 → **8.6 s**; 296 → **234 wpm**; pauses 400/500 → **680/700 ms** |
| Driving (brisk) | 18 → **9 words** ("Your EMI of 8,500 is due on the 15th."); 7.9 → **2.9 s** |
| Next turn | 11 → **6 words**; 4.5 → **2.4 s** |
| Routine (no profile) | identical words and timing |

The code adds no wait before the first word, but there is one trade-off. Kokoro builds a whole sentence before playing
any of it, and the brisk answer now starts with its content sentence instead of a quick filler. So the first sound
comes about 2.3 s later (median of 3 calls), but the caller hears the actual answer about 2.7 s sooner. A streaming
voice has no such cost: on OpenAI, the content sentence started in 1.19 s and the filler in 1.60 s. I kept the short
answer because the brief asks for one.

## What I tried, what failed, what I changed
- I tried `<break/>` tags in the LLM text and dropped them. Replies stream in pieces cut at spaces, so a tag could be
  split in half and spoken aloud.
- I left out the brief's pause before the first word: it would delay the reply, and the caller already waits a few
  seconds for the LLM. The pauses go between sentences instead.
- Brisk as pace alone kept every filler sentence, just spoken faster. So brisk now also asks for a short answer, which
  brought the trade-off above.
- I measured the speeds rather than guessing them. At 1.12, brisk changed OpenAI's voice less than it varies between
  runs on its own, so I raised it to 1.25. At 0.88, gentle was barely slower on Kokoro (only the pauses were audible),
  so I lowered it to 0.82.
- I tested Hinglish with my own voice. With `hi` or `multi`, Deepgram writes Hindi in Devanagari, which my romanized
  cues never matched. After I added Hindi-script cues, all 12 transcripts of my 4 recordings get the right profile.
- My first version ran on OpenAI (paid, not submitted): the same change through a simulated Twilio phone line, with
  `gpt-4o-mini-tts` (which takes tone instructions) and `gpt-4.1-mini`. Gentle was clearly stronger there (+20 to +23%
  plus a softer tone), and as a streaming voice it had no first-sound cost. I then moved to the default handlers and
  free services the brief asks for, and that move is what exposed the default handler's barge-in bug.

## Still unsolved, and what I'd do with more time
- Brisk's later first sound on Kokoro. Kokoro's server only splits text at sentence ends, so no setting fixes it. The
  fix is a streaming voice, or Kokoro on a GPU (not measured).
- Kokoro takes no tone instructions, so gentle is slower but not softer; on OpenAI's voice the instructions made it
  softer too.
- Moments that start from the agent: good or bad news, ₹1,24,500 read as words, IDs read in groups.
- The cues are keywords, so they miss indirect distress and ignore how the caller sounds. And asking for "one short
  sentence" could squeeze out a second new fact.
- There are smaller gaps too. Brisk ends after a gentle turn. Bolna's dead-air monitor flags any silence of 600 ms or
  more, so it flags gentle's 650 ms pauses. I turned off the "are you still there?" prompt in the demo. And two short
  sentences that arrive together share the voice's own pause instead of the profile's.
- With more time, I'd first use how the caller sounds (pace, pitch), not just their words. Then I'd keep brisk across a
  gentle turn, exempt intended pauses from the dead-air monitor, and try a free voice that streams within a sentence.

## How I worked, and how I used AI
About 6 hours of active work, mostly understanding Bolna's pipeline. In my earlier voice agent (LiveKit, Deepgram,
Cartesia), the framework trimmed history to what the listener heard; here Bolna does it in its own code with confirmed
marks, which I had to learn so the new pauses would not break it.

Claude Code helped map the repo, design, write tests first, write the code and build the harness. I checked it rather
than trusting it: I verified claims against the code, measured on the live services what the docs did not settle, and
ran every new test against untouched master, where it fails. Independent AI reviews found the brisk filler, false
triggers and a hint reaching knowledge-base agents; I verified and fixed each one. I can explain every line.

## Run it
- Setup, once: `python3.10 -m venv .venv && .venv/bin/pip install -e '.[dev]'` (as Bolna's CI does).
- Tests: `.venv/bin/python -m pytest -q tests/test_delivery_*.py tests/test_default_output_marks_turn.py`. They need no
  keys or services; I checked them on a fresh clone with Python 3.10 and 3.12.
- Audio: Kokoro (`docker run -d -p 8880:8880 ghcr.io/remsky/kokoro-fastapi-cpu:latest`), `ollama serve` with
  `gemma4:e4b`, `DEEPGRAM_AUTH_TOKEN` in `.env`; then `RUNS=3 demo/run_all.sh` and `.venv/bin/python demo/compare.py`.
