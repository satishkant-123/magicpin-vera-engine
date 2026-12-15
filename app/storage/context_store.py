from __future__ import annotations

import copy
import threading
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from app.schemas import VALID_SCOPES
from app.utils.hashing import short_hash
from app.utils.time_utils import utc_now_iso


@dataclass(frozen=True)
class ContextEntry:
    scope: str
    context_id: str
    version: int
    payload: Dict[str, Any]
    delivered_at: str
    stored_at: str
    ack_id: str


@dataclass(frozen=True)
class ContextSnapshot:
    categories: Dict[str, ContextEntry]
    merchants: Dict[str, ContextEntry]
    customers: Dict[str, ContextEntry]
    triggers: Dict[str, ContextEntry]


class ContextStore:
    """Thread-safe versioned context store keyed by (scope, context_id)."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._entries: Dict[Tuple[str, str], ContextEntry] = {}

    def put(
        self,
        scope: str,
        context_id: str,
        version: int,
        payload: Dict[str, Any],
        delivered_at: str,
    ) -> Tuple[int, Dict[str, Any]]:
        """Store or update a versioned context atomically.

        Returns (http_status, response_dict):
        - First valid version: 200 accepted=True
        - Same version: 200 accepted=True (idempotent no-op, existing entry preserved)
        - Higher version: 200 accepted=True (atomic full replacement)
        - Lower version: 409 accepted=False stale_version
        """
        if scope not in VALID_SCOPES:
            return 400, {
                "accepted": False,
                "reason": "invalid_scope",
                "details": f"Unsupported scope '{scope}'. Must be one of {list(VALID_SCOPES)}.",
            }
        if not context_id or not isinstance(context_id, str):
            return 400, {
                "accepted": False,
                "reason": "invalid_context_id",
                "details": "context_id must be a non-empty string.",
            }
        if version < 1:
            return 400, {
                "accepted": False,
                "reason": "invalid_version",
                "details": "version must be >= 1.",
            }

        key = (scope, context_id)
        payload_copy = copy.deepcopy(payload)
        with self._lock:
            existing = self._entries.get(key)
            if existing is not None:
                if version < existing.version:
                    return 409, {
                        "accepted": False,
                        "reason": "stale_version",
                        "current_version": existing.version,
                    }
                if version == existing.version:
                    # Idempotent no-op: keep original payload and ack metadata
                    return 200, {
                        "accepted": True,
                        "ack_id": existing.ack_id,
                        "stored_at": existing.stored_at,
                    }

            stored_at = utc_now_iso()
            ack_digest = short_hash({"scope": scope, "id": context_id, "v": version}, length=10)
            ack_id = f"ack_{scope}_{context_id}_v{version}_{ack_digest}"
            entry = ContextEntry(
                scope=scope,
                context_id=context_id,
                version=version,
                payload=payload_copy,
                delivered_at=delivered_at,
                stored_at=stored_at,
                ack_id=ack_id,
            )
            self._entries[key] = entry
            return 200, {
                "accepted": True,
                "ack_id": ack_id,
                "stored_at": stored_at,
            }

    def get(self, scope: str, context_id: str) -> Optional[ContextEntry]:
        with self._lock:
            return self._entries.get((scope, context_id))

    def snapshot(self) -> ContextSnapshot:
        """Return a point-in-time consistent snapshot across all four scopes."""
        with self._lock:
            categories: Dict[str, ContextEntry] = {}
            merchants: Dict[str, ContextEntry] = {}
            customers: Dict[str, ContextEntry] = {}
            triggers: Dict[str, ContextEntry] = {}
            for (scope, cid), entry in self._entries.items():
                if scope == "category":
                    categories[cid] = entry
                elif scope == "merchant":
                    merchants[cid] = entry
                elif scope == "customer":
                    customers[cid] = entry
                elif scope == "trigger":
                    triggers[cid] = entry
            return ContextSnapshot(
                categories=categories,
                merchants=merchants,
                customers=customers,
                triggers=triggers,
            )

    def counts(self) -> Dict[str, int]:
        with self._lock:
            counts = {"category": 0, "merchant": 0, "customer": 0, "trigger": 0}
            for scope, _ in self._entries.keys():
                if scope in counts:
                    counts[scope] += 1
            return counts

    def clear(self) -> int:
        with self._lock:
            n = len(self._entries)
            self._entries.clear()
            return n
