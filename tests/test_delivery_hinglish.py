"""Hinglish callers, as Deepgram actually transcribes them.

Every transcript below is Deepgram's real output for a recording in demo/caller (06-09), spoken by a person. Which
script comes back depends on the transcriber's language setting: `hi-Latn` writes Hindi in English letters, while `hi`
and nova-3 `multi` (the usual setting for callers who switch languages) write it in Devanagari, often mixed with
English words. The same caller must get the same delivery whichever setting the agent uses. (With `en`, Deepgram drops
the Hindi words altogether, so there is nothing to match.)
"""

import pytest

from bolna.helpers.delivery import BRISK, GENTLE, pick_delivery

# (recording, Deepgram setting, transcript, delivery a human agent would use)
TRANSCRIPTS = [
    # "Meri naukri chali gayi hai, abhi paise nahi hain."
    ("06", "nova-2/hi", "मेरी नौकरी चली गई है. अभी पैसे नहीं हैं.", GENTLE),
    ("06", "nova-2/hi-Latn", "Meri naukri chali gai hai. Abhi paise nahin hain.", GENTLE),
    ("06", "nova-3/multi", "मेरी नौकरी चली गई है. अभी पैसे नहीं हैं.", GENTLE),
    # "Last month job chali gayi, is week pay nahi kar paunga."
    ("07", "nova-2/hi", "Last month job चली गई. इस week पिए नहीं कर पाऊंगा.", GENTLE),
    ("07", "nova-2/hi-Latn", "Last month job chali gai. Is week PE nahin kar paoonga.", GENTLE),
    ("07", "nova-3/multi", "Last month job चली गई. इस week PA नहीं कर पाऊँगा.", GENTLE),
    # "Main gaadi chala raha hoon, jaldi boliye."
    ("08", "nova-2/hi", "मैं गाड़ी चला रहा हूं, जल्दी बोलिए.", BRISK),
    ("08", "nova-2/hi-Latn", "Main gaadi chala raha hoon. Jaldi bolie.", BRISK),
    ("08", "nova-3/multi", "मैं गाड़ी चला रहा हूँ, जल्दी बोलिये.", BRISK),
    # "Haan ji, bill mila hai, but abhi thoda tight hai." (the brief's own Hinglish line: mild, not distress)
    ("09", "nova-2/hi", "हां जी. Bill मिला है but अभी थोड़ा tight है.", None),
    ("09", "nova-2/hi-Latn", "Haan ji. Bill mila hai but abhi thoda tight hai.", None),
    ("09", "nova-3/multi", "हां जी, bill मिला है but अभी थोड़ा tight है.", None),
]


@pytest.mark.parametrize(
    "recording, setting, transcript, delivery", TRANSCRIPTS, ids=[f"{r}-{s}" for r, s, _, _ in TRANSCRIPTS]
)
def test_a_hinglish_caller_gets_the_same_delivery_in_either_script(recording, setting, transcript, delivery):
    assert pick_delivery(transcript) == delivery


# Each phrase on its own, so one cue matching cannot hide another that misses. Spellings are Deepgram's.
@pytest.mark.parametrize(
    "caller, delivery",
    [
        ("नौकरी चली गई", GENTLE),
        ("job चली गई", GENTLE),
        ("अभी पैसे नहीं हैं", GENTLE),
        ("पैसा नहीं है", GENTLE),
        ("payment नहीं कर पाऊंगा", GENTLE),
        ("pay nahin kar paoonga", GENTLE),
        ("मेरे पापा गुज़र गए", GENTLE),
        ("मम्मी अस्पताल में हैं", GENTLE),
        ("गाड़ी चला रहा हूं", BRISK),
        ("गाडी चला रही हूँ", BRISK),
        ("जल्दी बोलिए", BRISK),
        ("जल्दी बोलिये", BRISK),
        ("jaldi bolie", BRISK),
        ("ड्राइव कर रहा हूं", BRISK),
        ("मीटिंग में हूं", BRISK),
        ("टाइम नहीं है", BRISK),
        ("अभी टाइम नहीं है", BRISK),
        ("मेरे पास टाइम नहीं है, जल्दी", BRISK),
        ("abhi time nahi hai", BRISK),
        ("मैं पे नहीं कर पाऊंगा", GENTLE),
        ("पैसे नही है", GENTLE),
        ("मेरी माँ गुज़र गई", GENTLE),
    ],
)
def test_each_devanagari_cue_and_spelling_on_its_own(caller, delivery):
    assert pick_delivery(caller) == delivery


@pytest.mark.parametrize(
    "caller",
    [
        "हां जी, बिल मिला है",
        "मैं कल पेमेंट कर दूंगा",
        "गाड़ी की EMI कितनी है?",
        "क्या मैं UPI से पे कर सकता हूं?",
        # Scheduling and work, not hurry or distress (the same traps as in English).
        "कल टाइम नहीं है",
        "kal time nahi hai",
        "parso time nahi hai",
        "मैं हॉस्पिटल में काम करता हूं",
        # A qualifier on "no time" is scheduling: a false brisk lasts the whole call.
        "इस हफ्ते टाइम नहीं है",
        "बैंक जाने का टाइम नहीं है",
        "ओवरटाइम नहीं है",
        "bank jaane ka time nahi hai",
        # "पे" as a place or inside a word, not "pay".
        "फोन पे नहीं कर सकता",
        "रुपे नहीं कर सकता",
        # A date that passed, not a person.
        "due date गुज़र गई",
        "तारीख गुजर गई",
        "date guzar gayi",
    ],
)
def test_routine_devanagari_lines_get_no_delivery(caller):
    assert pick_delivery(caller) is None


def test_a_dotted_letter_matches_in_either_unicode_form():
    # "ड़" can arrive as one code point (U+095C) or as "ड" plus a nukta (U+0921 U+093C); both are the same word.
    assert pick_delivery("\u0917\u093e\u095c\u0940 चला रहा हूं") == BRISK
    assert pick_delivery("\u0917\u093e\u0921\u093c\u0940 चला रहा हूं") == BRISK
