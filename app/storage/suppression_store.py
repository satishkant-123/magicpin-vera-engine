from __future__ import annotations

import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, Optional, Set, Tuple

from app.config import settings
from app.utils.hashing import normalize_text_for_fingerprint
from app.utils.time_utils import hours_between


MERCHANT_RECIPIENT_MARKER = "__merchant__"


def recipient_key(merchant_id: str, customer_id: Optional[str]) -> Tuple[str, str]:
    return (merchant_id, customer_id if customer_id else MERCHANT_RECIPIENT_MARKER)


@dataclass
class SuppressionRecord:
    merchant_id: str
    recipient_id: str
    suppression_key: str
    last_sent_at: datetime
    trigger_id: str
    count: int = 1


class SuppressionStore:
    """Thread-safe recipient-scoped suppression, anti-spam, and WhatsApp session tracking."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._sent_trigger_ids: Set[Tuple[str, str, str]] = set()
        self._suppression_records: Dict[Tuple[str, str, str], SuppressionRecord] = {}
        self._recipient_last_sent: Dict[Tuple[str, str], datetime] = {}
        self._recipient_unanswered_nudges: Dict[Tuple[str, str], int] = {}
        self._recipient_opted_out: Dict[Tuple[str, str], str] = {}
        self._recipient_deferred_until: Dict[Tuple[str, str], datetime] = {}
        self._recipient_body_fingerprints: Dict[Tuple[str, str], Set[str]] = {}
        self._recipient_last_inbound_at: Dict[Tuple[str, str], datetime] = {}

    def check_eligible(
        self,
        merchant_id: str,
        customer_id: Optional[str],
        trigger_id: str,
        suppression_key: str,
        now_dt: datetime,
        urgency: int = 2,
        trigger_kind: str = "",
        has_valid_consent: bool = False,
    ) -> Tuple[bool, Optional[str]]:
        """Check whether sending to this recipient is allowed under suppression rules."""
        rkey = recipient_key(merchant_id, customer_id)
        with self._lock:
            if rkey in self._recipient_opted_out:
                return False, f"recipient_opted_out:{self._recipient_opted_out[rkey]}"

            defer_until = self._recipient_deferred_until.get(rkey)
            if defer_until is not None and now_dt < defer_until:
                return False, "recipient_deferred"

            if (rkey[0], rkey[1], trigger_id) in self._sent_trigger_ids:
                return False, "trigger_already_sent"

            if suppression_key and (rkey[0], rkey[1], suppression_key) in self._suppression_records:
                return False, "suppression_key_already_sent"

            unanswered = self._recipient_unanswered_nudges.get(rkey, 0)
            if unanswered >= settings.max_unanswered_nudges:
                # High-urgency genuine safety/compliance or consented appointment reminders
                # are still bounded if opted out, but routine nudges stop at 3 unanswered.
                if urgency < 5:
                    return False, "max_unanswered_nudges_reached"

            # Cooldown check: do not block genuine consented reminders/appointments or urgent safety alerts
            bypass_cooldown_kinds = {
                "supply_alert",
                "regulation_change",
                "appointment_tomorrow",
                "recall_due",
                "chronic_refill_due",
                "active_planning_intent",
            }
            last_sent = self._recipient_last_sent.get(rkey)
            if last_sent is not None and trigger_kind not in bypass_cooldown_kinds:
                if not (customer_id and has_valid_consent and urgency >= 3):
                    elapsed_h = hours_between(last_sent, now_dt)
                    cooldown_h = settings.default_cooldown_hours_by_urgency.get(urgency, 24)
                    if elapsed_h is not None and elapsed_h < cooldown_h:
                        return False, f"recipient_cooldown_{cooldown_h}h"

            return True, None

    def is_duplicate_body(self, merchant_id: str, customer_id: Optional[str], body: str) -> bool:
        rkey = recipient_key(merchant_id, customer_id)
        fp = normalize_text_for_fingerprint(body)
        if not fp:
            return False
        with self._lock:
            return fp in self._recipient_body_fingerprints.get(rkey, set())

    def record_send(
        self,
        merchant_id: str,
        customer_id: Optional[str],
        trigger_id: str,
        suppression_key: str,
        body: str,
        sent_at: datetime,
        is_proactive_nudge: bool = True,
    ) -> None:
        rkey = recipient_key(merchant_id, customer_id)
        fp = normalize_text_for_fingerprint(body)
        with self._lock:
            if trigger_id:
                self._sent_trigger_ids.add((rkey[0], rkey[1], trigger_id))
            if suppression_key:
                skey = (rkey[0], rkey[1], suppression_key)
                rec = self._suppression_records.get(skey)
                if rec is None:
                    self._suppression_records[skey] = SuppressionRecord(
                        merchant_id=rkey[0],
                        recipient_id=rkey[1],
                        suppression_key=suppression_key,
                        last_sent_at=sent_at,
                        trigger_id=trigger_id,
                        count=1,
                    )
                else:
                    rec.last_sent_at = sent_at
                    rec.count += 1
            self._recipient_last_sent[rkey] = sent_at
            if is_proactive_nudge:
                self._recipient_unanswered_nudges[rkey] = self._recipient_unanswered_nudges.get(rkey, 0) + 1
            if fp:
                self._recipient_body_fingerprints.setdefault(rkey, set()).add(fp)

    def record_inbound_reply(
        self,
        merchant_id: str,
        customer_id: Optional[str],
        received_at: datetime,
        is_auto_reply: bool = False,
    ) -> None:
        rkey = recipient_key(merchant_id, customer_id)
        with self._lock:
            if not is_auto_reply:
                self._recipient_unanswered_nudges[rkey] = 0
                self._recipient_last_inbound_at[rkey] = received_at

    def record_opt_out(self, merchant_id: str, customer_id: Optional[str], reason: str) -> None:
        rkey = recipient_key(merchant_id, customer_id)
        with self._lock:
            self._recipient_opted_out[rkey] = reason

    def is_opted_out(self, merchant_id: str, customer_id: Optional[str]) -> bool:
        rkey = recipient_key(merchant_id, customer_id)
        with self._lock:
            return rkey in self._recipient_opted_out

    def record_deferral(
        self, merchant_id: str, customer_id: Optional[str], from_dt: datetime, wait_seconds: int
    ) -> None:
        rkey = recipient_key(merchant_id, customer_id)
        until_dt = from_dt + timedelta(seconds=max(0, wait_seconds))
        with self._lock:
            existing = self._recipient_deferred_until.get(rkey)
            if existing is None or until_dt > existing:
                self._recipient_deferred_until[rkey] = until_dt

    def is_in_session_window(
        self,
        merchant_id: str,
        customer_id: Optional[str],
        now_dt: datetime,
        session_hours: Optional[int] = None,
    ) -> bool:
        """True if recipient sent an inbound human message within the last 24h simulated window."""
        rkey = recipient_key(merchant_id, customer_id)
        limit = session_hours if session_hours is not None else settings.whatsapp_session_hours
        with self._lock:
            last_in = self._recipient_last_inbound_at.get(rkey)
            if last_in is None:
                return False
            elapsed = hours_between(last_in, now_dt)
            return elapsed is not None and 0.0 <= elapsed <= float(limit)

    def unanswered_count(self, merchant_id: str, customer_id: Optional[str]) -> int:
        rkey = recipient_key(merchant_id, customer_id)
        with self._lock:
            return self._recipient_unanswered_nudges.get(rkey, 0)

    def clear(self) -> int:
        with self._lock:
            total = (
                len(self._sent_trigger_ids)
                + len(self._suppression_records)
                + len(self._recipient_opted_out)
            )
            self._sent_trigger_ids.clear()
            self._suppression_records.clear()
            self._recipient_last_sent.clear()
            self._recipient_unanswered_nudges.clear()
            self._recipient_opted_out.clear()
            self._recipient_deferred_until.clear()
            self._recipient_body_fingerprints.clear()
            self._recipient_last_inbound_at.clear()
            return total
