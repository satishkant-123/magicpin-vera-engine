from __future__ import annotations

from enum import Enum


class ConversationState(str, Enum):
    INITIATED = "INITIATED"
    ENGAGED = "ENGAGED"
    QUALIFYING = "QUALIFYING"
    ACTION_READY = "ACTION_READY"
    AWAITING_CONFIRMATION = "AWAITING_CONFIRMATION"
    DEFERRED = "DEFERRED"
    AUTO_REPLY_SUSPECTED = "AUTO_REPLY_SUSPECTED"
    COMPLETED = "COMPLETED"
    ENDED = "ENDED"
    OPTED_OUT = "OPTED_OUT"


TERMINAL_STATES = {
    ConversationState.COMPLETED.value,
    ConversationState.ENDED.value,
    ConversationState.OPTED_OUT.value,
}
