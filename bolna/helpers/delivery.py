"""How a reply is spoken, picked from what the caller just said.

The pick is made from the caller's final transcript before the LLM starts, so it costs the first word nothing. It
travels to the synthesizer on meta_info under DELIVERY_META_KEY as a profile name, never in the text: nothing here
can be spoken or show up in a transcript. No profile (the usual case) leaves a reply exactly as it was.
"""

import re
import unicodedata
from dataclasses import dataclass
from typing import Optional

from bolna.enums import ChatRole

DELIVERY_META_KEY = "delivery"

GENTLE = "gentle"
BRISK = "brisk"


@dataclass(frozen=True)
class Delivery:
    # Multiplies the voice's configured speed for this reply.
    speed_factor: float
    # Silence after a sentence and after a clause, in place of pcm_shaping's SENTENCE_PAUSE_MS / CLAUSE_PAUSE_MS.
    sentence_pause_ms: int
    clause_pause_ms: int
    # How the voice should sound, for speech models that take instructions.
    instructions: str
    # A note for the LLM on this reply's request only (never history, never the transcript). None adds nothing.
    llm_hint: Optional[str] = None


PROFILES = {
    GENTLE: Delivery(
        # Measured on Kokoro: 0.88 slowed speech by only 9-11%, so only the pauses were audible; 0.82 slows it by
        # 16-19%. Below 0.81 the voice drops off a cliff (+26-29% at 0.80).
        speed_factor=0.82,
        sentence_pause_ms=650,
        clause_pause_ms=250,
        instructions=(
            "Speak slowly and softly, in a warm, sincere and calm voice, like someone who has just heard "
            "difficult news from the listener. Never sound cheerful or rushed."
        ),
    ),
    BRISK: Delivery(
        # Measured on gpt-4o-mini-tts: 1.12 moved pace by 5-14% (inside its run-to-run spread); 1.25 by 23% with the
        # smallest spread; above 1.25 the voice gets no faster.
        speed_factor=1.25,
        sentence_pause_ms=120,
        clause_pause_ms=40,
        instructions="Speak briskly and clearly, efficient and to the point, with no drawn-out words.",
        # Pace alone leaves the filler in ("I understand you are driving. I will keep this very short.").
        llm_hint=(
            "The caller is short of time. Say what you were going to say in one short sentence, straight to the "
            "point, with no acknowledgement and no filler."
        ),
    ),
}

# Cues are matched on the lowercased transcript with typographic apostrophes folded, so "I’m" reads as "i'm".
_GENTLE_CUES = re.compile(
    r"\b(?:"
    r"(?:lost|lose|losing) (?:my|our) (?:job|jobs|work(?! (?:phone|id|badge|laptop|bag|email|number))"
    r"|income(?! (?:proof|tax|certificate|statement|slip))|business(?! card))"
    r"|laid off|(?:got|been|was) fired|fired me"
    r"|(?:don'?t|do not) have (?:a|any) job|(?:company|business|shop) (?:has )?(?:shut|closed) down"
    r"|salary (?:has not|hasn'?t|did not|didn'?t|is not|isn'?t) (?:come|credited|been (?:paid|credited))"
    r"|unemployed|jobless|(?:i'?m|i am|i'?ve been|i have been) out of work"
    # "My phone died" is not a bereavement: a death cue names the person.
    r"|passed away|funeral|death in the family"
    r"|(?:my|our) (?:father|mother|dad|mom|mum|papa|mummy|husband|wife|son|daughter|brother|sister|child|baby"
    r"|grandfather|grandmother|uncle|aunt)(?: has| had| just)? (?:died|expired|is no more)"
    r"|(?<!work )(?<!works )(?<!worked )in (?:the )?hospital|hospitali[sz]ed|hospital (?:me|mein|mai)"
    r"|medical emergency"
    r"|(?:can'?t|cannot|can not|unable to) afford"
    # Not "can't pay right now": said while driving, it means "not at the wheel", not "I have no money". Not "can't
    # pay this month by card" either: that is about the channel.
    r"|(?:can'?t|cannot|can not|unable to|not able to) pay (?:this (?:week|month)|anything)"
    r"(?! (?:by|with|through|via|using|from)\b)"
    r"|(?:won'?t|will not) be able to pay"
    r"|(?:i have|i'?ve got|i got) no money|no money (?:left|at all)|(?:don'?t|do not) have (?:any )?money"
    r"|(?:financial|money) (?:problems?|trouble|difficult(?:y|ies)|crisis)"
    # A hard time in life, not "a hard time hearing you".
    r"|going through a (?:very |really )?(?:difficult|tough|hard|bad) time"
    r"|having a (?:very |really )?(?:difficult|tough|hard|bad) time"
    r"(?= *(?:$|[,.!?]|lately|these days|right now|at the moment|financially|with money))"
    # Struggling with money, not "struggling to hear you".
    r"|(?:i'?m|i am) (?:really |a bit |financially )?struggling(?= *(?:$|[,.!?]|financially"
    r"|with (?:money|my emi|the emi|(?:the )?payments?|(?:the )?bills?)|to (?:pay|manage|make ends meet)))"
    r"|n(?:au|o)kri (?:chali|chhut|chhoot|chut) (?:gayi|gai)"
    r"|job (?:chali|chhut|chhoot|chut) (?:gayi|gai)"
    r"|paise? nahi?n? (?:hai|hain)|paisa nahi?n? hai"
    # Spellings as Deepgram's hi-Latn writes them too ("paoonga").
    r"|(?:pay|payment|bhar) nahi?n? kar (?:paunga|paoonga|paaunga|paungi|payenge|paayenge|sakta|sakti|sakte)"
    # A person who passed away, not a due date that passed ("date guzar gayi").
    r"|(?<!date )(?<!tarikh )(?<!tareekh )(?<!time )(?<!waqt )guzar (?:gaye|gayi|gaya)"
    # Someone had an accident; not a payment that went through "by accident".
    r"|(?:had|met with|was in|been in|got into) an? (?:\w+ )?accident|accident (?:ho gaya|hua)"
    r")\b"
)

_BRISK_CUES = re.compile(
    r"\b(?:"
    # Driving right now, not driving for a living ("I'm driving a cab for Ola"): that would be brisk for the whole call.
    r"(?:i'?m|i am) (?:currently |still )?driving"
    r"(?! (?:a|an|auto|cab|taxi|truck|lorry|tempo|bus|rickshaw|uber|ola|for)\b)"
    r"|(?:i'?m|i am) on the road|(?:i'?m|i am) in the middle of something|(?:i'?m|i am) in meeting"
    r"|make it (?:quick|fast|short)|(?:be|keep it) (?:quick|brief|short)|hurry up|get to the point"
    r"|only have (?:a (?:minute|second|moment)|a few minutes|(?:two|2) minutes)"
    r"|(?<!not )(?<!not really )in a (?:hurry|rush)|(?:i'?m|i am) in a meeting"
    # Busy now, not "busy on the fifteenth".
    r"|(?:i'?m|i am) (?:a bit |really |very )?busy(?= *(?:$|[,.!?]|right now|now|at the moment|at work))"
    # Short of time now, not "don't have time tomorrow / to go to the bank / till Friday": only when nothing about
    # when or what follows.
    r"|(?:don'?t|do not) have (?:much |any )?time"
    r"(?= *(?:$|[,.!?]|now|right now|at the moment|for this|to (?:talk|chat|listen|speak)))"
    r"|gaadi chala (?:raha|rahi)|drive kar (?:raha|rahi)"
    r"|jaldi (?:bolo|boliye|bolie|bataiye|bataie|batao|karo|kariye)"
    r"|short (?:me|mein) (?:bolo|boliye|bataiye|batao)"
    r"|meeting (?:me|mein) (?:hoon|hu|hun)"
    # Short of time now: only with nothing narrowing it down before ("kal", "bank jaane ka" make it scheduling).
    r"|(?:^|(?<=[,.!?] )|(?<=\babhi )|(?<=\bab )|(?<=\baaj )|(?<=\bmere paas )|(?<=\bmujhe ))time nahi?n? hai"
    r")\b"
)


# The same Hinglish cues in Devanagari, which is what Deepgram writes with language "hi" or nova-3 "multi" (often mixed
# with English words: "job चली गई"). Matched without \b: Python's word boundary does not treat Devanagari vowel signs as
# word characters, so "चली" never ends on one. Text and patterns are both NFC, so a dotted letter ("ड़") matches whether
# it arrives as one code point or two.
def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


_GENTLE_CUES_DEVANAGARI = re.compile(
    _nfc(
        "(?:नौकरी|जॉब|job) (?:चली|छूट|छुट) (?:गई|गयी)"
        "|पैसे नहीं? (?:है|हैं)|पैसा नहीं? है"
        # "पे" only as "I can't pay" ("मैं पे नहीं..."), not "फोन पे" (on PhonePe) or inside "रुपे".
        "|(?:(?:^|(?<=मैं )|(?<=अभी )|(?<=अब )|(?<=आज ))पे|(?<![\u0900-\u097f\\w])(?:pay|payment|पेमेंट|भर))"
        " नहीं? कर (?:पाऊंगा|पाऊँगा|पाउंगा|पाऊगा|पाऊंगी|पाऊँगी|पाएंगे|पाएँगे|सकता|सकती|सकते)"
        # A person who passed away, not a due date that passed ("तारीख गुजर गई").
        "|(?<!तारीख )(?<!डेट )(?<!date )(?<!समय )(?<!वक्त )(?<!time )(?:गुज़र|गुजर) (?:गए|गई|गया|गये|गयी)"
        "|(?:अस्पताल|हॉस्पिटल|hospital) में(?! काम)"
    )
)

_BRISK_CUES_DEVANAGARI = re.compile(
    _nfc(
        "(?:गाड़ी|गाडी) चला (?:रहा|रही)|(?:ड्राइव|drive) कर (?:रहा|रही)"
        "|जल्दी (?:बोलो|बोलिए|बोलिये|बताओ|बताइए|बताइये|करो|करिए|कीजिए)"
        "|(?:शॉर्ट|short) में (?:बोलो|बोलिए|बोलिये|बताओ|बताइए|बताइये)"
        "|(?:मीटिंग|meeting) में (?:हूं|हूँ|हु|हुं)"
        # Short of time now: only with nothing narrowing it down before ("इस हफ्ते", "बैंक जाने का", or "ओवर-").
        "|(?:^|(?<=[,.!?।] )|(?<=अभी )|(?<=अब )|(?<=आज )|(?<=मेरे पास )|(?<=मुझे )|(?<=abhi )|(?<=aaj )"
        "|(?<=mere paas ))(?:टाइम|समय|time) नहीं? है"
    )
)


def _normalized(transcript: str) -> str:
    return " ".join(_nfc(transcript).lower().replace("’", "'").replace("‘", "'").split())


def pick_delivery(transcript: str, previous: Optional[str] = None) -> Optional[str]:
    """The profile for the reply to this caller turn, or None for today's delivery.

    Distress outranks hurry. Gentle lasts one reply: the turn after is ordinary business again. Brisk holds for the
    rest of the call, since a caller who is driving is still driving when they stop saying so.
    """
    text = _normalized(transcript or "")
    if _GENTLE_CUES.search(text) or _GENTLE_CUES_DEVANAGARI.search(text):
        return GENTLE
    if _BRISK_CUES.search(text) or _BRISK_CUES_DEVANAGARI.search(text) or previous == BRISK:
        return BRISK
    return None


def with_delivery_hint(messages: list, delivery: Optional[str]) -> list:
    """The LLM request with the profile's hint in front of the caller's latest turn.

    Only the request changes: a new list is returned and the history it was built from is not modified. Unchanged
    (the same list) when the profile has no hint or there is no text caller turn.
    """
    profile = PROFILES.get(delivery) if delivery else None
    if not profile or not profile.llm_hint:
        return messages
    last_user = next((i for i in range(len(messages) - 1, -1, -1) if messages[i].get("role") == ChatRole.USER), None)
    if last_user is None or not isinstance(messages[last_user].get("content"), str):
        return messages
    hinted = {**messages[last_user], "content": f"[{profile.llm_hint}]\n{messages[last_user]['content']}"}
    return [*messages[:last_user], hinted, *messages[last_user + 1 :]]
