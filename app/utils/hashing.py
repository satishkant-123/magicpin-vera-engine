from __future__ import annotations

import hashlib
import json
import re
from typing import Any


def canonical_json(obj: Any) -> str:
    """Serialize any JSON-like structure deterministically."""
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)


def canonical_hash(obj: Any) -> str:
    """Return full deterministic SHA-256 hex digest of obj."""
    return hashlib.sha256(canonical_json(obj).encode("utf-8")).hexdigest()


def short_hash(obj: Any, length: int = 12) -> str:
    return canonical_hash(obj)[:length]


def normalize_text_for_fingerprint(text: str) -> str:
    """Normalize WhatsApp message text for auto-reply and anti-repetition fingerprinting."""
    if not text:
        return ""
    lowered = text.lower().strip()
    lowered = re.sub(r"[^\w\s]", " ", lowered)
    lowered = re.sub(r"\s+", " ", lowered).strip()
    return lowered
