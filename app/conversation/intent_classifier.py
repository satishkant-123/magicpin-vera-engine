from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class IntentResult:
    intent: str
    confidence: float
    matched_rule: str
    selected_slot_index: Optional[int] = None
    objection_type: Optional[str] = None


_OPT_OUT_PATTERNS = (
    r"\bstop messaging\b",
    r"\bstop sending\b",
    r"\bstop messages\b",
    r"\bdo not message\b",
    r"\bdon'?t message\b",
    r"\bunsubscribe\b",
    r"\bremove me\b",
    r"\bmat bhejo\b",
    r"\bmessage mat\b",
    r"\bband karo\b",
    r"\bblock kar\b",
)

_HOSTILITY_PATTERNS = (
    r"\buseless spam\b",
    r"\bthis is spam\b",
    r"\bstop bothering\b",
    r"\bwhy are you bothering\b",
    r"\bannoying\b",
    r"\bbakwas\b",
    r"\bfaltu\b",
    r"\bget lost\b",
    r"\bshut up\b",
)

_WAIT_PATTERNS = (
    r"\bnot today\b",
    r"\bnot now\b",
    r"\bonly after\b",
    r"\bafter (?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|weekend)\b",
    r"\babhi nahi\b",
    r"\babhi nahin\b",
    r"\bbaad mein\b",
    r"\bbaad me\b",
    r"\blater\b",
    r"\bnext week\b",
    r"\bnext month\b",
    r"\btomorrow\b",
    r"\bkal baat\b",
    r"\bcall me later\b",
    r"\bi[' ]?m busy\b",
    r"\bbusy right now\b",
    r"\bgive me some time\b",
    r"\bthoda time\b",
    r"\bmaybe later\b",
)

_REJECTION_PATTERNS = (
    r"\bnot interested\b",
    r"\bno thanks\b",
    r"\bno thank you\b",
    r"\bdon'?t want\b",
    r"\bdo not want\b",
    r"\bnahi chahiye\b",
    r"\bzaroorat nahi\b",
    r"\bneed nahi\b",
    r"\bcancel\b",
    r"^(no|nahi|nahin|naa?)[.! ]*$",
)

_OFF_TOPIC_PATTERNS = (
    r"\bgst\b",
    r"\bincome tax\b",
    r"\btax filing\b",
    r"\bfile my\b",
    r"\bloan\b",
    r"\bweather\b",
    r"\bcricket score\b",
    r"\btrain ticket\b",
    r"\bflight\b",
)

_RESCHEDULE_PATTERNS = (
    r"\breschedule\b",
    r"\banother time\b",
    r"\bdifferent time\b",
    r"\bdifferent slot\b",
    r"\balag time\b",
    r"\bkoi aur time\b",
    r"\bchange slot\b",
)

_OBJECTION_MAP = (
    ("expensive", (r"\btoo expensive\b", r"\bexpensive\b", r"\bmehnga\b", r"\bcostly\b", r"\btoo much\b")),
    ("no_time", (r"\bno time\b", r"\btime nahi\b", r"\bdon'?t have time\b", r"\btoo busy\b")),
    ("already_running", (r"\balready running\b", r"\balready have\b", r"\bpehle se\b", r"\balready doing\b")),
    ("roi_doubt", (r"\bexpected benefit\b", r"\bwhat roi\b", r"\bkya fayda\b", r"\bwill it work\b", r"\bworth it\b")),
)

_PRICE_PATTERNS = (
    r"\bhow much\b",
    r"\bprice\b",
    r"\bcost\b",
    r"\bfee\b",
    r"\bcharges\b",
    r"\bkitna\b",
    r"\bkitne\b",
    r"\brate\b",
    r"\bpricing\b",
)

_PERFORMANCE_QUESTION_PATTERNS = (
    r"\bwhy are my (?:views|calls|clicks|leads|impressions)\b",
    r"\bviews (?:decreasing|dropping|down|low)\b",
    r"\bcalls (?:decreasing|dropping|down|low)\b",
    r"\bperformance (?:down|dip|dropping)\b",
)

_DIFFERENT_SERVICE_PATTERNS = (
    r"\bdifferent service\b",
    r"\bsomething else\b",
    r"\banother service\b",
    r"\balag service\b",
    r"\bother service\b",
)

_ACCEPTANCE_PATTERNS = (
    r"\blet'?s do it\b",
    r"\blets do it\b",
    r"\bgo ahead\b",
    r"\bproceed\b",
    r"\bconfirm\b",
    r"\bwhat'?s next\b",
    r"\bwhats next\b",
    r"\bshow me (?:a |the )?draft\b",
    r"\bshare (?:a |the )?draft\b",
    r"\bdo it\b",
    r"\bsend it\b",
    r"\bsend me\b",
    r"\bdraft it\b",
    r"\bshare it\b",
    r"\bmujhe magicpin\b",
    r"\bkar do\b",
    r"\bkardo\b",
    r"\bchalo karte\b",
    r"\bchalo\b",
    r"\btheek hai\b",
    r"\bbhejo\b",
    r"\bbhej do\b",
    r"\bhaan\b",
    r"\bhanji\b",
    r"\byes\b",
    r"\byep\b",
    r"\byeah\b",
    r"\bsure\b",
    r"\bokay\b",
    r"\bok\b",
)

_DETAILS_PATTERNS = (
    r"\btell me more\b",
    r"\bmore details\b",
    r"\bexplain\b",
    r"\bhow does\b",
    r"\bkaise\b",
    r"\bwhat is\b",
    r"\bcan you share\b",
    r"\bkya hai\b",
)


def classify_intent(message: str, offered_slots: Optional[List[str]] = None) -> IntentResult:
    """Deterministic, negation-aware intent classifier across EN, HI, and Hinglish."""
    raw = (message or "").strip()
    text = raw.lower()
    if not text:
        return IntentResult("AMBIGUOUS", 0.3, "empty_message")

    # 1. Explicit opt-out always wins
    for pat in _OPT_OUT_PATTERNS:
        if re.search(pat, text):
            return IntentResult("OPT_OUT", 0.99, pat)

    # 2. Hostility
    for pat in _HOSTILITY_PATTERNS:
        if re.search(pat, text):
            return IntentResult("HOSTILITY", 0.96, pat)

    # 3. Negation + deferral ("Yes, but not today", "Haan, lekin abhi nahi")
    for pat in _WAIT_PATTERNS:
        if re.search(pat, text):
            return IntentResult("REQUEST_WAIT", 0.92, pat)

    # 4. Explicit rejection ("I don't want to proceed", "Not interested")
    for pat in _REJECTION_PATTERNS:
        if re.search(pat, text):
            return IntentResult("REJECTION", 0.93, pat)

    # 5. Off-topic curveballs
    for pat in _OFF_TOPIC_PATTERNS:
        if re.search(pat, text):
            return IntentResult("OFF_TOPIC", 0.90, pat)

    # 6. Rescheduling
    for pat in _RESCHEDULE_PATTERNS:
        if re.search(pat, text):
            return IntentResult("RESCHEDULE", 0.90, pat)

    # 7. Slot selection when slots were offered or explicit slot digit
    if offered_slots:
        m_digit = re.match(r"^(?:option\s*)?([1-9])\b", text)
        if m_digit:
            idx = int(m_digit.group(1)) - 1
            if 0 <= idx < len(offered_slots):
                return IntentResult("SLOT_SELECTION", 0.95, "slot_number", selected_slot_index=idx)
        for idx, slot in enumerate(offered_slots):
            slot_tokens = [tok for tok in re.findall(r"[a-z0-9]+", slot.lower()) if len(tok) >= 2]
            if slot_tokens and sum(1 for tok in slot_tokens if tok in text) >= 2:
                return IntentResult("SLOT_SELECTION", 0.90, "slot_text_match", selected_slot_index=idx)

    # 8. Objections (checked before generic positive words)
    for obj_type, pats in _OBJECTION_MAP:
        for pat in pats:
            if re.search(pat, text):
                return IntentResult("OBJECTION", 0.88, pat, objection_type=obj_type)

    # 9. Price / performance / service pivot questions
    for pat in _DIFFERENT_SERVICE_PATTERNS:
        if re.search(pat, text):
            return IntentResult("DIFFERENT_SERVICE", 0.90, pat)

    for pat in _PERFORMANCE_QUESTION_PATTERNS:
        if re.search(pat, text):
            return IntentResult("PERFORMANCE_QUESTION", 0.90, pat)

    for pat in _PRICE_PATTERNS:
        if re.search(pat, text):
            return IntentResult("PRICE_QUESTION", 0.87, pat)

    # 10. Acceptance / commitment to act
    for pat in _ACCEPTANCE_PATTERNS:
        if re.search(pat, text):
            # Distinguish immediate action request vs detail request
            if any(w in text for w in ("what's next", "whats next", "let's do it", "lets do it", "go ahead", "proceed", "confirm", "kar do", "kardo", "draft", "send", "do it", "mujhe magicpin", "judna", "judrna", "join")):
                return IntentResult("ACTION_REQUEST", 0.94, pat)
            return IntentResult("ACCEPTANCE", 0.90, pat)

    # 11. Request for details
    for pat in _DETAILS_PATTERNS:
        if re.search(pat, text):
            return IntentResult("REQUEST_DETAILS", 0.84, pat)

    if "?" in text:
        return IntentResult("REQUEST_DETAILS", 0.65, "question_mark")

    # Merchant gave substantive text (e.g., answering curious_ask_due)
    if len(text.split()) >= 2:
        return IntentResult("SUBSTANTIVE_ANSWER", 0.72, "multi_word_reply")

    return IntentResult("AMBIGUOUS", 0.4, "fallback")
