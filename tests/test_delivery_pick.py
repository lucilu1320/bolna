"""Which delivery a reply gets is picked from the caller's words alone, before the LLM writes anything.

Most turns get none and sound as they do today; distress gets "gentle", a caller short of time gets "brisk".
A wrongly gentle routine turn is a defect, not a harmless extra, so the routine lines below must stay unprofiled.
"""

import pytest

from bolna.helpers.delivery import BRISK, GENTLE, PROFILES, pick_delivery


@pytest.mark.parametrize(
    "caller",
    [
        "I lost my job last month. I can't pay this week.",
        "I got laid off in October",
        "My father passed away, I couldn't arrange the money",
        "Honestly I can't afford it right now",
        "My mother is in the hospital",
        "Meri naukri chali gayi hai, abhi paise nahi hain",
        "Main is mahine pay nahi kar paunga",
        "My husband expired last month",
        "My father is no more",
        "They fired me",
        "I have no money",
        "I won't be able to pay this month",
        "I'm really struggling with the payments",
        "My son had an accident",
        "I am not able to pay this month",
        "I don't have any money",
        "I don't have a job right now",
        "My salary has not come for three months",
        "We had a medical emergency",
        "There was a death in the family",
        "My company shut down",
        "Nokri chali gayi",
        "Paisa nahi hai",
        "I am going through a very difficult time",
        "I'm having a really hard time these days",
        "My salary isn't credited yet",
    ],
)
def test_distress_gets_the_gentle_delivery(caller):
    assert pick_delivery(caller) == GENTLE


@pytest.mark.parametrize(
    "caller",
    [
        "I'm driving, make it quick",
        "Can you keep it short, I'm in a hurry",
        "I am in a meeting",
        "Gaadi chala raha hoon, jaldi boliye",
        "I'm on the road, can you be fast",
        "Can you hurry up",
        "Get to the point",
        "I only have a minute",
        "I'm in the middle of something",
        "Abhi drive kar raha hoon",
        "I don't have time right now",
        "I don't have time to talk",
        "I only have a few minutes",
        "I'm in meeting",
    ],
)
def test_a_caller_short_of_time_gets_the_brisk_delivery(caller):
    assert pick_delivery(caller) == BRISK


@pytest.mark.parametrize(
    "caller",
    [
        "Yes, I got the bill.",
        "Haan ji, bill mila hai, but abhi thoda tight hai",
        "Can I pay by UPI?",
        "I can't pay by card, can I use UPI instead?",
        "I'm not driving, go ahead",
        "What is my EMI amount?",
        "",
        # Words that look like a cue but are not one. A false brisk lasts the whole call.
        "I'm not in a hurry",
        "I'm driving a cab for Ola these days",
        "I am driving auto",
        "I'm busy on the fifteenth, can we do the sixteenth?",
        "I got your message while driving yesterday",
        "I'm struggling to hear you",
        "My phone died",
        "The payment went twice by accident",
        "I just got out of work",
        "I don't have time till Friday to arrange it",
        "I do not have much time left on this plan",
        "I work in the hospital, so call after six",
        "I lost my business card with the loan number",
        "I cannot pay this month by card, can I use UPI?",
        # Scheduling, not hurry: a false brisk would last the whole call.
        "I don't have time tomorrow",
        "I don't have time to go to the bank",
        "I don't have time this week",
        "I'm not really in a hurry",
        # Trouble on the line, not in life.
        "I'm having a hard time hearing you",
        "I'm having a tough time with the network",
        "I lost my work phone",
        "I lost my income proof",
        "My wife works in the hospital",
        "I worked in the hospital for years",
    ],
)
def test_routine_lines_get_no_delivery(caller):
    assert pick_delivery(caller) is None


def test_cant_pay_while_driving_is_hurry_not_distress():
    # "Right now" here means "not while I'm at the wheel", not "I have no money".
    assert pick_delivery("I can't pay right now, I'm driving") == BRISK


def test_distress_outranks_hurry():
    assert pick_delivery("I'm driving to the hospital, my wife was in an accident") == GENTLE


def test_brisk_holds_for_the_rest_of_the_call():
    # The caller is still driving on the next turn, though they no longer say so.
    assert pick_delivery("Okay, what is the amount?", previous=BRISK) == BRISK


def test_gentle_lasts_one_reply():
    # The next turn is ordinary business; staying soft for it is the global-slowdown failure.
    assert pick_delivery("Okay, please check the date", previous=GENTLE) is None


def test_distress_while_brisk_switches_to_gentle():
    assert pick_delivery("I lost my job, that's why", previous=BRISK) == GENTLE


def test_every_picked_name_is_a_profile():
    assert set(PROFILES) == {GENTLE, BRISK}


def test_profiles_move_pace_and_pauses_in_opposite_directions():
    gentle, brisk = PROFILES[GENTLE], PROFILES[BRISK]
    assert gentle.speed_factor < 1 < brisk.speed_factor
    assert brisk.sentence_pause_ms < 300 < gentle.sentence_pause_ms
    assert brisk.clause_pause_ms < 120 < gentle.clause_pause_ms
