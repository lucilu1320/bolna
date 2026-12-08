# Before / after, measured on the recorded calls

Compare each scenario's before and after calls from what was recorded, and write demo/out/COMPARISON.md.

Pace and pauses are measured on the agent's audio as the caller heard it, not read from settings: speech is any
20 ms frame above SPEECH_RMS, a pause is a silent run of at least PAUSE_MIN_MS inside a reply. Word gaps inside a
sentence are shorter than that, so what is counted is the pause between sentences and clauses.

## loan

Listen: `demo/out/loan/moment_before_then_after.wav` (the moment alone), or the whole calls in `demo/out/loan/before_then_after.wav`

| Reply to | | Delivery | First audio after caller stops (harness / bolna) | Reply length | Pace (words per min, pauses excluded) | Pauses inside the reply (ms) |
|---|---|---|---|---|---|---|
| 01_loan_distress.wav | **before** | none | 4.82 s / 4.53 s | 7.24 s | 296 | [400, 500, 260] |
| 01_loan_distress.wav | **after** | gentle | 4.81 s / 4.44 s | 8.56 s | 234 | [680, 700] |

First audio after the caller stops, across 3 runs (harness, seconds): it varies run to run, mostly with how fast the LLM starts.

| Reply | Before: median (runs) | After: median (runs) |
|---|---|---|
| 1 | 5.42 (26.26, 5.42, 4.82) | 5.02 (5.02, 5.7, 4.81) |

What the LLM wrote, per reply:

- before: I am sorry to hear about your job loss. We understand things can be tough right now. Would you like me to check if we can move your due date?
- after: I am sorry to hear about your job loss. I understand things are difficult right now. Can I check if we can move your due date for you?

What the voice was asked for (after the welcome):

- before:
  - speed 1.00: I am sorry to hear about your job loss.
  - speed 1.00: We understand things can be tough right now.
  - speed 1.00: Would you like me to check if we can move your due date?
- after:
  - speed 0.82: I am sorry to hear about your job loss.
  - speed 0.82: I understand things are difficult right now.
  - speed 0.82: Can I check if we can move your due date for you?

History the LLM sees next / transcript, after:

- history: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- history: `user:  i lost my job last month i can't pay this week`
- history: `assistant:  I am sorry to hear about your job loss. I understand things are difficult right now. Can I check if we can move your due date for you?`
- transcript: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- transcript: `user:  i lost my job last month i can't pay this week`
- transcript: `assistant: I am sorry to hear about your job loss. I understand things are difficult right now. Can I check if we can move your due date for you?`

History / transcript, before:

- history: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- history: `user:  i lost my job last month i can't pay this week`
- history: `assistant:  I am sorry to hear about your job loss. We understand things can be tough right now. Would you like me to check if we can move your due date?`
- transcript: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- transcript: `user:  i lost my job last month i can't pay this week`
- transcript: `assistant:  I am sorry to hear about your job loss. We understand things can be tough right now. Would you like me to check if we can move your due date?`

## driving

Listen: `demo/out/driving/moment_before_then_after.wav` (the moment alone), or the whole calls in `demo/out/driving/before_then_after.wav`

| Reply to | | Delivery | First audio after caller stops (harness / bolna) | Reply length | Pace (words per min, pauses excluded) | Pauses inside the reply (ms) |
|---|---|---|---|---|---|---|
| 02_driving.wav | **before** | none | 5.14 s / 4.77 s | 7.92 s | 205 | [780, 1520, 360] |
| 02_driving.wav | **after** | brisk | 8.11 s / 7.78 s | 2.88 s | 213 | [340] |
| 03_routine.wav | **before** | none | 5.56 s / 5.42 s | 4.46 s | 174 | [300, 360] |
| 03_routine.wav | **after** | brisk | 6.12 s / 5.97 s | 2.42 s | 168 | [280] |

First audio after the caller stops, across 3 runs (harness, seconds): it varies run to run, mostly with how fast the LLM starts.

| Reply | Before: median (runs) | After: median (runs) |
|---|---|---|
| 1 | 5.14 (4.82, 5.6, 5.14) | 7.49 (7.49, 6.72, 8.11) |
| 2 | 6.76 (6.76, 7.72, 5.56) | 6.12 (6.01, 7.47, 6.12) |

What the LLM wrote, per reply:

- before: I understand you are driving. I will keep this very short. You just need to pay 8,500 rupees.
- after: Your EMI of 8,500 is due on the 15th.
- before: The amount due is 8,500 rupees. This is for your EMI.
- after: The amount due is 8,500 rupees.

What the voice was asked for (after the welcome):

- before:
  - speed 1.00: I understand you are driving.
  - speed 1.00: I will keep this very short.
  - speed 1.00: You just need to pay 8,500 rupees.
  - speed 1.00: The amount due is 8,500 rupees.
  - speed 1.00: This is for your EMI.
- after:
  - speed 1.25: Your EMI of 8,500 is due on the 15th.
  - speed 1.25: The amount due is 8,500 rupees.

History the LLM sees next / transcript, after:

- history: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- history: `user:  i'm driving make it quick`
- history: `assistant:  Your EMI of 8,500 is due on the 15th.`
- history: `user:  okay what's the amount`
- history: `assistant:  The amount due is 8,500 rupees.`
- transcript: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- transcript: `user:  i'm driving make it quick`
- transcript: `assistant:  Your EMI of 8,500 is due on the 15th.`
- transcript: `user:  okay what's the amount`
- transcript: `assistant: The amount due is 8,500 rupees.`

History / transcript, before:

- history: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- history: `user:  i'm driving make it quick`
- history: `assistant:  I understand you are driving. I will keep this very short. You just need to pay 8,500 rupees.`
- history: `user:  okay what's the amount`
- history: `assistant:  The amount due is 8,500 rupees. This is for your EMI.`
- transcript: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- transcript: `user:  i'm driving make it quick`
- transcript: `assistant:  I understand you are driving. I will keep this very short. You just need to pay 8,500 rupees.`
- transcript: `user:  okay what's the amount`
- transcript: `assistant:  The amount due is 8,500 rupees. This is for your EMI.`

## routine

Listen: `demo/out/routine/moment_before_then_after.wav` (the moment alone), or the whole calls in `demo/out/routine/before_then_after.wav`

| Reply to | | Delivery | First audio after caller stops (harness / bolna) | Reply length | Pace (words per min, pauses excluded) | Pauses inside the reply (ms) |
|---|---|---|---|---|---|---|
| 03_routine.wav | **before** | none | 5.93 s / 5.84 s | 5.4 s | 190 | [320, 340] |
| 03_routine.wav | **after** | none | 5.43 s / 5.3 s | 5.4 s | 190 | [300, 360] |

First audio after the caller stops, across 3 runs (harness, seconds): it varies run to run, mostly with how fast the LLM starts.

| Reply | Before: median (runs) | After: median (runs) |
|---|---|---|
| 1 | 5.93 (6.14, 5.61, 5.93) | 5.76 (5.91, 5.76, 5.43) |

What the LLM wrote, per reply:

- before: The EMI amount is 8,500 rupees. It was due on the 15th of this month.
- after: The EMI amount is 8,500 rupees. It was due on the 15th of this month.

What the voice was asked for (after the welcome):

- before:
  - speed 1.00: The EMI amount is 8,500 rupees.
  - speed 1.00: It was due on the 15th of this month.
- after:
  - speed 1.00: The EMI amount is 8,500 rupees.
  - speed 1.00: It was due on the 15th of this month.

History the LLM sees next / transcript, after:

- history: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- history: `user:  okay what's the amount`
- history: `assistant:  The EMI amount is 8,500 rupees. It was due on the 15th of this month.`
- transcript: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- transcript: `user:  okay what's the amount`
- transcript: `assistant: The EMI amount is 8,500 rupees. It was due on the 15th of this month.`

History / transcript, before:

- history: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- history: `user:  okay what's the amount`
- history: `assistant:  The EMI amount is 8,500 rupees. It was due on the 15th of this month.`
- transcript: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- transcript: `user:  okay what's the amount`
- transcript: `assistant:  The EMI amount is 8,500 rupees. It was due on the 15th of this month.`

## interrupted

Listen: `demo/out/interrupted/moment_before_then_after.wav` (the moment alone), or the whole calls in `demo/out/interrupted/before_then_after.wav`

| Reply to | | Delivery | First audio after caller stops (harness / bolna) | Reply length | Pace (words per min, pauses excluded) | Pauses inside the reply (ms) |
|---|---|---|---|---|---|---|
| 01_loan_distress.wav | **before** | none | 4.77 s / 4.4 s | 3.0 s | cut by caller | [1000] |
| 01_loan_distress.wav | **after** | gentle | 5.1 s / 4.72 s | 3.0 s | cut by caller | [680] |
| 05_barge_in_long.wav | **before** | none | 5.62 s / 5.49 s | 4.8 s | 175 | [320, 360] |
| 05_barge_in_long.wav | **after** | none | 4.44 s / 4.25 s | 3.26 s | 122 | [320] |

First audio after the caller stops, across 3 runs (harness, seconds): it varies run to run, mostly with how fast the LLM starts.

| Reply | Before: median (runs) | After: median (runs) |
|---|---|---|
| 1 | 4.97 (6.05, 4.97, 4.77) | 5.92 (5.92, 6.01, 5.1) |
| 2 | 5.82 (8.03, 5.82, 5.62) | 5.29 (5.72, 5.29, 4.44) |

The interrupted reply, before:

- **LLM wrote:** I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if we can move your due date for you?
- **Voice was sent (before the cut):** I am sorry to hear about your job loss. (speed 1.00) | We understand things can be tough right now. (speed 1.00) | Can I check if we can move your due date for you? (speed 1.00)
- **Caller heard:** 5.44 s of the reply, then cut in; 890 ms of audio already sent was dropped unplayed
- **Why that much:** the caller started talking about 3.01 s into the reply; Bolna credits nothing said after the caller's first word, and a sentence only once it has finished
- **History kept:**  I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if we can move your due date for you?
- **Transcript shows:**  I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if we can move your due date for you?

The interrupted reply, after:

- **LLM wrote:** I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if we can move your due date for you?
- **Voice was sent (before the cut):** I am sorry to hear about your job loss. (speed 0.82) | We understand things can be tough right now. (speed 0.82) | Can I check if we can move your due date for you? (speed 0.82)
- **Caller heard:** 5.41 s of the reply, then cut in; 210 ms of audio already sent was dropped unplayed
- **Why that much:** the caller started talking about 3.01 s into the reply; Bolna credits nothing said after the caller's first word, and a sentence only once it has finished
- **History kept:** I am sorry to hear about your job loss.
- **Transcript shows:** I am sorry to hear about your job loss.

What the LLM wrote, per reply:

- before: I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if we can move your due date for you?
- after: I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if we can move your due date for you?
- before: The EMI amount is 8,500 rupees. It was due on the 15th.
- after: The EMI amount is 8,500 rupees.

What the voice was asked for (after the welcome):

- before:
  - speed 1.00: I am sorry to hear about your job loss.
  - speed 1.00: We understand things can be tough right now.
  - speed 1.00: Can I check if we can move your due date for you?
  - speed 1.00: The EMI amount is 8,500 rupees.
  - speed 1.00: It was due on the 15th.
- after:
  - speed 0.82: I am sorry to hear about your job loss.
  - speed 0.82: We understand things can be tough right now.
  - speed 0.82: Can I check if we can move your due date for you?
  - speed 1.00: The EMI amount is 8,500 rupees.

History the LLM sees next / transcript, after:

- history: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- history: `user:  i lost my job last month i can't pay this week`
- history: `assistant: I am sorry to hear about your job loss.`
- history: `user:  wait wait sorry okay what's the amount`
- history: `assistant:  The EMI amount is 8,500 rupees.`
- transcript: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- transcript: `user:  i lost my job last month i can't pay this week`
- transcript: `assistant: I am sorry to hear about your job loss.`
- transcript: `user:  wait wait sorry okay what's the amount`
- transcript: `assistant: The EMI amount is 8,500 rupees.`

History / transcript, before:

- history: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- history: `user:  i lost my job last month i can't pay this week`
- history: `assistant:  I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if we can move your due date for you?`
- history: `user:  wait wait sorry okay what's the amount`
- history: `assistant:  The EMI amount is 8,500 rupees. It was due on the 15th.`
- transcript: `assistant: Hello, this is Priya from QuickLoan, calling about your EMI of 8,500 rupees due on the 15th. Is now a good time to talk?`
- transcript: `user:  i lost my job last month i can't pay this week`
- transcript: `assistant:  I am sorry to hear about your job loss. We understand things can be tough right now. Can I check if we can move your due date for you?`
- transcript: `user:  wait wait sorry okay what's the amount`
- transcript: `assistant:  The EMI amount is 8,500 rupees. It was due on the 15th.`
