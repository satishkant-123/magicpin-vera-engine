from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class AutoReplyAnalysis:
    is_auto_reply: bool
    confidence: str  # "none" | "ambiguous" | "clear"
    matched_pattern: Optional[str] = None
    repeat_count: int = 0


_CLEAR_AUTO_REPLY_PATTERNS = (
    r"\bthank you for contacting\b",
    r"\bthanks for contacting\b",
    r"\bthank you for reaching out\b",
    r"\bour team will respond shortly\b",
    r"\bwe will get back to you\b",
    r"\bwe['’]?ll get back to you\b",
    r"\bautomated assistant\b",
    r"\bautomated reply\b",
    r"\bauto[- ]?reply\b",
    r"\bcurrently away\b",
    r"\bout of office\b",
    r"\bunavailable right now\b",
    r"\bmain ek automated assistant\b",
    r"\bhamari team tak pahuncha\b",
    r"\baapki jaankari ke liye bahut[- ]?bahut shukriya\b",
)

_AMBIGUOUS_AUTO_REPLY_PATTERNS = (
    r"\bwill reply soon\b",
    r"\bplease leave your message\b",
    r"\bworking hours\b",
    r"\bteam will connect\b",
)


def detect_auto_reply(
    message: str,
    conv_repeat_count: int = 0,
    recipient_repeat_count: int = 0,
) -> AutoReplyAnalysis:
    """Detect WhatsApp Business canned auto-replies via pattern + cross-conversation repetition."""
    text = (message or "").lower().strip()
    max_repeat = max(conv_repeat_count, recipient_repeat_count)

    for pat in _CLEAR_AUTO_REPLY_PATTERNS:
        if re.search(pat, text):
            return AutoReplyAnalysis(
                is_auto_reply=True,
                confidence="clear",
                matched_pattern=pat,
                repeat_count=max_repeat,
            )

    for pat in _AMBIGUOUS_AUTO_REPLY_PATTERNS:
        if re.search(pat, text):
            return AutoReplyAnalysis(
                is_auto_reply=True,
                confidence="ambiguous",
                matched_pattern=pat,
                repeat_count=max_repeat,
            )

    if max_repeat >= 2:
        return AutoReplyAnalysis(
            is_auto_reply=True,
            confidence="clear" if max_repeat >= 3 else "ambiguous",
            matched_pattern="repeated_fingerprint",
            repeat_count=max_repeat,
        )

    return AutoReplyAnalysis(
        is_auto_reply=False,
        confidence="none",
        matched_pattern=None,
        repeat_count=max_repeat,
    )
