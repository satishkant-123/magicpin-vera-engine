from __future__ import annotations

import threading
import time

from app.conversation.reply_handler import ReplyEngine
from app.storage.context_store import ContextStore
from app.storage.conversation_store import ConversationStore
from app.storage.suppression_store import SuppressionStore


class AppState:
    """Thread-safe container holding all runtime stores and engines."""

    def __init__(self) -> None:
        self.start_monotonic: float = time.monotonic()
        self.context_store = ContextStore()
        self.conversation_store = ConversationStore()
        self.suppression_store = SuppressionStore()
        self.reply_engine = ReplyEngine(
            context_store=self.context_store,
            conversation_store=self.conversation_store,
            suppression_store=self.suppression_store,
        )
        self.tick_lock = threading.Lock()
        self._conv_seq = 0

    def next_conversation_id(self, merchant_id: str, trigger_id: str, customer_id: str | None) -> str:
        """Generate a unique, descriptive conversation_id that never reuses an existing ID."""
        existing = self.conversation_store.active_conversation_ids()
        base_target = customer_id if customer_id else merchant_id
        short_target = base_target[:24]
        short_trg = trigger_id[:24]
        while True:
            self._conv_seq += 1
            cid = f"conv_{short_target}_{short_trg}_{self._conv_seq:04d}"
            if cid not in existing:
                return cid

    def reset(self) -> dict[str, int]:
        ctx_n = self.context_store.clear()
        conv_n = self.conversation_store.clear()
        sup_n = self.suppression_store.clear()
        self._conv_seq = 0
        return {"contexts": ctx_n, "conversations": conv_n, "suppressions": sup_n}


app_state = AppState()
