from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional


def utc_now_iso() -> str:
    """Operational wall-clock UTC timestamp (only for server uptime & ack stored_at)."""
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def parse_iso_datetime(value: Optional[str]) -> Optional[datetime]:
    """Parse ISO-8601 datetime or YYYY-MM-DD date string into a timezone-aware UTC datetime.

    Compatible with Python 3.9+ (handles trailing 'Z' and date-only strings).
    Returns None if empty or unparseable.
    """
    if not value or not isinstance(value, str):
        return None
    s = value.strip()
    if not s:
        return None
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        # Handle YYYY-MM-DD or common formats cleanly
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                dt = datetime.strptime(s, fmt)
                break
            except ValueError:
                continue
        else:
            return None

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_expired(expires_at: Optional[str], now_dt: Optional[datetime]) -> bool:
    """Return True if expires_at is present, valid, and strictly before or equal to now_dt."""
    if not expires_at or now_dt is None:
        return False
    exp_dt = parse_iso_datetime(expires_at)
    if exp_dt is None:
        return False
    return exp_dt <= now_dt


def hours_between(start_dt: Optional[datetime], end_dt: Optional[datetime]) -> Optional[float]:
    if start_dt is None or end_dt is None:
        return None
    return (end_dt - start_dt).total_seconds() / 3600.0


def days_between(start_str: Optional[str], end_str: Optional[str]) -> Optional[int]:
    d1 = parse_iso_datetime(start_str)
    d2 = parse_iso_datetime(end_str)
    if d1 is None or d2 is None:
        return None
    return (d2.date() - d1.date()).days


def format_human_date(iso_str: Optional[str]) -> str:
    """Format an ISO date/datetime deterministically into readable date like '15 Dec 2026' preserving local offset."""
    if not iso_str or not isinstance(iso_str, str):
        return str(iso_str or "")
    s = iso_str.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return f"{dt.day} {dt.strftime('%b %Y')}"
    except ValueError:
        dt = parse_iso_datetime(iso_str)
        if dt is None:
            return str(iso_str or "")
        return f"{dt.day} {dt.strftime('%b %Y')}"
