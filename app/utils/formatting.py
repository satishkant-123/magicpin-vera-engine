from __future__ import annotations

import re
from typing import Any


_URL_RE = re.compile(r"(https?://\S+|www\.\S+)", re.IGNORECASE)
_PLACEHOLDER_RE = re.compile(r"(\{\{?\w+\}?\}|<phone>|<redacted>|\[placeholder\])", re.IGNORECASE)


def contains_url(text: str) -> bool:
    return bool(_URL_RE.search(text or ""))


def has_unresolved_placeholders(text: str) -> bool:
    return bool(_PLACEHOLDER_RE.search(text or ""))


def sanitize_whitespace(text: str) -> str:
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in (text or "").splitlines()]
    # Collapse >2 consecutive blank lines
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def format_inr(amount: Any) -> str:
    """Format an integer/numeric amount with Indian grouping if >= 1000, prefixed with ₹."""
    try:
        n = int(round(float(amount)))
    except (TypeError, ValueError):
        return f"₹{amount}"
    s = str(abs(n))
    if len(s) <= 3:
        formatted = s
    else:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted = ",".join(reversed(groups)) + "," + last3
    sign = "-" if n < 0 else ""
    return f"{sign}₹{formatted}"


def format_rate_pct(rate: float) -> str:
    """Format a decimal rate (e.g. 0.021 -> '2.1%', 0.38 -> '38%')."""
    pct = rate * 100.0
    if abs(pct - round(pct)) < 0.05:
        return f"{int(round(pct))}%"
    return f"{pct:.1f}%"


def format_pct_change(delta_pct: float) -> str:
    """Format a relative decimal change (e.g. 0.18 -> '+18%', -0.30 -> '-30%')."""
    pct = round(delta_pct * 100.0)
    sign = "+" if pct > 0 else ""
    return f"{sign}{pct}%"
