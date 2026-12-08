# The voice alone: same text, rendered 5 times per profile

How much a delivery profile changes the voice, against how much the voice varies on its own.

One call per side cannot tell a small change from the speech model's run-to-run variation: in the recorded calls,
two replies with identical settings differed in pace by about 15%. Here the same sentences are rendered RENDERS times
per profile, with the requests built by the branch's own OPENAISynthesizer._speech_request, so they are exactly what a
call sends. Speech length is measured on the audio with leading and trailing silence cut. The pause after each
sentence is the profile's own silence, added by Bolna, so it is exact and is not measured here.

    python demo/voice_variance.py      -> demo/out/VOICE_VARIANCE.md

## loan reply (30 words, 3 sentences)

| Profile | Speech only, mean ± sd (s) | Pace, words/min | Pauses Bolna adds between sentences | Whole reply as heard (s) |
|---|---|---|---|---|
| none (today) | 6.26 ± 0.01 | 287 | 2 × 300 ms | 6.86 |
| gentle | 7.33 ± 0.01 | 245 | 2 × 650 ms | 8.63 |
| brisk | 5.36 ± 0.00 | 336 | 2 × 120 ms | 5.60 |

## driving reply (30 words, 3 sentences)

| Profile | Speech only, mean ± sd (s) | Pace, words/min | Pauses Bolna adds between sentences | Whole reply as heard (s) |
|---|---|---|---|---|
| none (today) | 8.86 ± 0.00 | 203 | 2 × 300 ms | 9.46 |
| gentle | 10.66 ± 0.01 | 169 | 2 × 650 ms | 11.96 |
| brisk | 7.39 ± 0.05 | 244 | 2 × 120 ms | 7.63 |
