from __future__ import annotations

import copy
import threading
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Dict, List, Optional, Set

from app.utils.hashing import normalize_text_for_fingerprint


@dataclass
class ConversationRecord:
    conversation_id: str
    merchant_id: str
    customer_id: Optional[str]
    send_as: str
    trigger_id: Optional[str] = None
    trigger_kind: Optional[str] = None
    suppression_key: Optional[str] = None
    state: str = "INITIATED"
    original_proposal: Dict[str, Any] = field(default_factory=dict)
    last_cta: str = "open_ended"
    last_outbound_body: str = ""
    last_inbound_at: Optional[datetime] = None
    created_at: Optional[datetime] = None
    turn_count: int = 1
    outbound_bodies: List[str] = field(default_factory=list)
    outbound_fingerprints: Set[str] = field(default_factory=set)
    inbound_history: List[Dict[str, Any]] = field(default_factory=list)
    processed_turns: Dict[int, Dict[str, Any]] = field(default_factory=dict)
    turn_payload_hashes: Dict[int, str] = field(default_factory=dict)
    detected_intents: List[str] = field(default_factory=list)
    known_objections: List[str] = field(default_factory=list)
    pending_action: Optional[str] = None
    selected_slot: Optional[str] = None
    consecutive_auto_replies: int = 0
    repeated_reply_fingerprints: Dict[str, int] = field(default_factory=dict)
    preferred_language: Optional[str] = None
    synthetic: bool = False


class ConversationStore:
    """Thread-safe conversation state store with idempotent turn tracking and cross-conversation auto-reply history."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._conversations: Dict[str, ConversationRecord] = {}
        # Tracks normalized inbound message fingerprints per (merchant_id, customer_id_or_marker)
        # across conversation IDs (crucial when simulator rotates conversation IDs).
        self._recipient_auto_reply_counts: Dict[str, Dict[str, int]] = {}

    def get(self, conversation_id: str) -> Optional[ConversationRecord]:
        with self._lock:
            return self._conversations.get(conversation_id)

    def create(self, record: ConversationRecord) -> None:
        fp = normalize_text_for_fingerprint(record.last_outbound_body)
        if fp:
            record.outbound_fingerprints.add(fp)
        if record.last_outbound_body and record.last_outbound_body not in record.outbound_bodies:
            record.outbound_bodies.append(record.last_outbound_body)
        with self._lock:
            self._conversations[record.conversation_id] = record

    def has_active_for_action(
        self, merchant_id: str, customer_id: Optional[str], suppression_key: str, trigger_id: str
    ) -> bool:
        """Check whether a non-terminal conversation already exists for the same recipient+action."""
        terminal = {"COMPLETED", "ENDED", "OPTED_OUT"}
        with self._lock:
            for rec in self._conversations.values():
                if rec.merchant_id != merchant_id or rec.customer_id != customer_id:
                    continue
                if rec.state in terminal:
                    continue
                if trigger_id and rec.trigger_id == trigger_id:
                    return True
                if suppression_key and rec.suppression_key == suppression_key:
                    return True
            return False

    def active_conversation_ids(self) -> Set[str]:
        with self._lock:
            return set(self._conversations.keys())

    def record_recipient_message_fingerprint(self, merchant_id: str, customer_id: Optional[str], message: str) -> int:
        """Increment and return how many times this normalized message was seen for this recipient."""
        rkey = f"{merchant_id}:{customer_id or '__merchant__'}"
        fp = normalize_text_for_fingerprint(message)
        if not fp:
            return 0
        with self._lock:
            counts = self._recipient_auto_reply_counts.setdefault(rkey, {})
            counts[fp] = counts.get(fp, 0) + 1
            return counts[fp]

    def get_recipient_message_count(self, merchant_id: str, customer_id: Optional[str], message: str) -> int:
        rkey = f"{merchant_id}:{customer_id or '__merchant__'}"
        fp = normalize_text_for_fingerprint(message)
        if not fp:
            return 0
        with self._lock:
            return self._recipient_auto_reply_counts.get(rkey, {}).get(fp, 0)

    def get_or_create_for_reply(
        self,
        conversation_id: str,
        merchant_id: Optional[str],
        customer_id: Optional[str],
        from_role: str,
    ) -> ConversationRecord:
        with self._lock:
            existing = self._conversations.get(conversation_id)
            if existing is not None:
                return existing
            send_as = "merchant_on_behalf" if (from_role == "customer" or customer_id) else "vera"
            rec = ConversationRecord(
                conversation_id=conversation_id,
                merchant_id=merchant_id or "unknown_merchant",
                customer_id=customer_id,
                send_as=send_as,
                state="ENGAGED",
                synthetic=True,
            )
            self._conversations[conversation_id] = rec
            return rec

    def save_turn_result(
        self,
        conversation_id: str,
        turn_number: int,
        payload_hash: str,
        response: Dict[str, Any],
    ) -> None:
        with self._lock:
            rec = self._conversations.get(conversation_id)
            if rec is None:
                return
            rec.processed_turns[turn_number] = copy.deepcopy(response)
            rec.turn_payload_hashes[turn_number] = payload_hash
            body = response.get("body")
            if body:
                rec.last_outbound_body = body
                rec.outbound_bodies.append(body)
                fp = normalize_text_for_fingerprint(body)
                if fp:
                    rec.outbound_fingerprints.add(fp)
            if response.get("cta"):
                rec.last_cta = response["cta"]

    def get_lock(self) -> threading.RLock:
        return self._lock

    def clear(self) -> int:
        with self._lock:
            n = len(self._conversations)
            self._conversations.clear()
            self._recipient_auto_reply_counts.clear()
            return n
