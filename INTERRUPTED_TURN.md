# One interrupted turn, as text

The gentle loan reply, cut into by the caller about 3 s in. From the recorded call's
`demo/out/interrupted/after/report.json` (history, transcript, voice requests, timing; master's is in `before/`).
Listen to `demo/out/interrupted/moment_before_then_after.wav`.

- **LLM wrote:** I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if
  we can move your due date for you?
- **Voice was sent:** all three sentences, one request each, at speed 0.82, with 650 ms of silence between sentences.
- **Caller heard:** about 3.0 s of the reply, then started talking: "wait wait sorry, okay what's the amount" (Bolna
  ignores 3 words or fewer). The line was cleared 5.4 s in, dropping the 0.2 s of audio still queued.
- **History kept:** "I am sorry to hear about your job loss." Bolna credits a sentence only once it has finished, and
  nothing after the caller's first word.
- **Transcript shows:** "I am sorry to hear about your job loss." No tone, speed or pause appears anywhere in the text.

**On master, with the same default handlers, history kept all three sentences**, including the date offer the caller
never heard, so the next turn's LLM would believe it had made it. The default output handler recorded its marks
without the reply's `turn_id` and `response_uid`, so after the barge-in `sync_history` found nothing to trim. The
branch records them as the telephony handlers do (`tests/test_default_output_marks_turn.py`, which fails on master).
