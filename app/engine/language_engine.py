from __future__ import annotations

import re
from typing import Any, Dict, List, Optional


_DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
_HINGLISH_MARKERS = {
    "haan", "han", "nahi", "nahin", "abhi", "baad", "chalo", "kar", "kardo",
    "bhejo", "bhej", "aap", "apke", "aapka", "aapki", "mujhe", "kya", "theek",
    "accha", "shukriya", "dhanyawad", "mat", "samajh", "hain", "hai", "hun",
    "hoon", "karo", "chalega", "batao", "judna", "judrna", "mein", "se", "ko",
    "ke", "ki", "lekin", "bilkul", "zaroor",
}


def detect_message_language(text: str) -> str:
    """Detect whether an inbound message is Devanagari Hindi, Hinglish, or English."""
    if not text:
        return "en"
    if _DEVANAGARI_RE.search(text):
        return "hi"
    tokens = set(re.findall(r"[a-z]+", text.lower()))
    hits = len(tokens & _HINGLISH_MARKERS)
    if hits >= 2 or (hits == 1 and len(tokens) <= 4):
        return "hi-en mix"
    return "en"


def normalize_language_code(raw: Optional[str]) -> str:
    if not raw or not isinstance(raw, str):
        return "en"
    s = raw.strip().lower()
    if s in ("en", "english"):
        return "en"
    if s in ("hi", "hindi"):
        return "hi"
    if "hi" in s and ("mix" in s or "en" in s):
        return "hi-en mix"
    if "ta" in s:
        return "ta-en mix"
    if "te" in s:
        return "te-en mix"
    if "kn" in s:
        return "kn-en mix"
    if "mr" in s:
        return "mr-en mix"
    return "en"


def resolve_target_language(
    merchant: Dict[str, Any],
    customer: Optional[Dict[str, Any]] = None,
    send_as: str = "vera",
    live_reply_messages: Optional[List[str]] = None,
) -> str:
    """Resolve target language honoring explicit preference without assuming Hindi from supported languages."""
    if send_as == "merchant_on_behalf" and customer is not None:
        cident = customer.get("identity") if isinstance(customer.get("identity"), dict) else {}
        return normalize_language_code(cident.get("language_pref"))

    # Live reply language takes highest precedence for ongoing merchant conversations
    if live_reply_messages:
        for msg in reversed(live_reply_messages):
            detected = detect_message_language(msg)
            if detected != "en":
                return detected

    ident = merchant.get("identity") if isinstance(merchant.get("identity"), dict) else {}
    explicit_pref = ident.get("language_pref") or ident.get("preferred_language")
    if explicit_pref:
        return normalize_language_code(str(explicit_pref))

    # Check recent merchant messages in conversation_history
    history = merchant.get("conversation_history")
    if isinstance(history, list):
        for turn in reversed(history):
            if isinstance(turn, dict) and turn.get("from") == "merchant":
                detected = detect_message_language(str(turn.get("body", "")))
                if detected != "en":
                    return detected

    return "en"


def regional_greeting(lang: str) -> str:
    if lang == "hi":
        return "Namaste"
    if lang == "ta-en mix":
        return "Vanakkam"
    if lang == "te-en mix":
        return "Namaskaram"
    if lang == "kn-en mix":
        return "Namaskara"
    if lang == "mr-en mix":
        return "Namaskar"
    return "Hi"
