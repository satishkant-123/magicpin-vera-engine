from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field, ConfigDict


VALID_SCOPES = ("category", "merchant", "customer", "trigger")
VALID_CTAS = (
    "binary_yes_no",
    "open_ended",
    "multi_choice_slot",
    "binary_confirm_cancel",
    "none",
)


class ContextPushRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    scope: str
    context_id: str
    version: int
    payload: Dict[str, Any]
    delivered_at: str


class ContextAckResponse(BaseModel):
    accepted: bool = True
    ack_id: str
    stored_at: str


class ContextConflictResponse(BaseModel):
    accepted: bool = False
    reason: str = "stale_version"
    current_version: int


class ContextErrorResponse(BaseModel):
    accepted: bool = False
    reason: str
    details: str


class TickRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    now: str
    available_triggers: List[str] = Field(default_factory=list)


class TickAction(BaseModel):
    conversation_id: str
    merchant_id: str
    customer_id: Optional[str] = None
    send_as: Literal["vera", "merchant_on_behalf"]
    trigger_id: str
    template_name: str
    template_params: List[str]
    body: str
    cta: str
    suppression_key: str
    rationale: str


class TickResponse(BaseModel):
    actions: List[TickAction] = Field(default_factory=list)


class ReplyRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    conversation_id: str
    merchant_id: Optional[str] = None
    customer_id: Optional[str] = None
    from_role: str
    message: str
    received_at: str
    turn_number: int


class ReplySendResponse(BaseModel):
    action: Literal["send"] = "send"
    body: str
    cta: str
    rationale: str


class ReplyWaitResponse(BaseModel):
    action: Literal["wait"] = "wait"
    wait_seconds: int
    rationale: str


class ReplyEndResponse(BaseModel):
    action: Literal["end"] = "end"
    rationale: str


class HealthResponse(BaseModel):
    status: str = "ok"
    uptime_seconds: int
    contexts_loaded: Dict[str, int]


class MetadataResponse(BaseModel):
    team_name: str
    team_members: List[str]
    model: str
    approach: str
    contact_email: str
    version: str
    submitted_at: str


class TeardownResponse(BaseModel):
    status: str = "wiped"
    cleared: Dict[str, int]
