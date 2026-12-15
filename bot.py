from __future__ import annotations

from typing import Any, Optional

from app.conversation.reply_handler import ReplyEngine
from app.engine.composer import compose_pure
from app.main import app  # noqa: F401
from app.schemas import ReplyRequest
from app.storage.context_store import ContextStore
from app.storage.conversation_store import ConversationStore
from app.storage.suppression_store import SuppressionStore


def compose(
    category: dict,
    merchant: dict,
    trigger: dict,
    customer: dict | None = None,
) -> dict:
    """Pure, deterministic 4-context message composition contract."""
    return compose_pure(
        category=category,
        merchant=merchant,
        trigger=trigger,
        customer=customer,
    )


def respond(state: Any, merchant_message: str) -> dict:
    """Optional multi-turn handler compatible with challenge-brief §7.4."""
    if isinstance(state, dict):
        conv_id = str(state.get("conversation_id") or "conv_stateless")
        merchant_id = state.get("merchant_id")
        customer_id = state.get("customer_id")
        from_role = str(state.get("from_role") or ("customer" if customer_id else "merchant"))
        turn_number = int(state.get("turn_number") or 2)
        received_at = str(state.get("received_at") or "2026-04-26T10:30:00Z")
    else:
        conv_id = str(getattr(state, "conversation_id", "conv_stateless"))
        merchant_id = getattr(state, "merchant_id", None)
        customer_id = getattr(state, "customer_id", None)
        from_role = str(getattr(state, "from_role", "customer" if customer_id else "merchant"))
        turn_number = int(getattr(state, "turn_number", 2))
        received_at = str(getattr(state, "received_at", "2026-04-26T10:30:00Z"))

    engine = ReplyEngine(ContextStore(), ConversationStore(), SuppressionStore())
    req = ReplyRequest(
        conversation_id=conv_id,
        merchant_id=merchant_id,
        customer_id=customer_id,
        from_role=from_role,
        message=merchant_message,
        received_at=received_at,
        turn_number=turn_number,
    )
    _, res = engine.handle_reply(req)
    return res
