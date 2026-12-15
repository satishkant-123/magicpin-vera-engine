from __future__ import annotations

import json
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.config import settings
from app.schemas import ContextPushRequest
from app.state import app_state
from app.utils.time_utils import parse_iso_datetime


router = APIRouter(prefix="/v1", tags=["context"])


@router.post("/context")
async def push_context(request: Request) -> JSONResponse:
    raw_bytes = await request.body()
    if len(raw_bytes) > settings.max_context_bytes:
        return JSONResponse(
            status_code=400,
            content={
                "accepted": False,
                "reason": "payload_too_large",
                "details": f"Payload size {len(raw_bytes)} exceeds limit of {settings.max_context_bytes} bytes.",
            },
        )

    try:
        raw_json = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        return JSONResponse(
            status_code=400,
            content={
                "accepted": False,
                "reason": "malformed_json",
                "details": f"Invalid JSON body: {exc}",
            },
        )

    if not isinstance(raw_json, dict):
        return JSONResponse(
            status_code=400,
            content={
                "accepted": False,
                "reason": "malformed_request",
                "details": "Request body must be a JSON object.",
            },
        )

    try:
        body = ContextPushRequest.model_validate(raw_json)
    except ValidationError as exc:
        return JSONResponse(
            status_code=400,
            content={
                "accepted": False,
                "reason": "malformed_request",
                "details": str(exc.errors()[0].get("msg", "Validation error")) if exc.errors() else "Validation error",
            },
        )

    if parse_iso_datetime(body.delivered_at) is None:
        return JSONResponse(
            status_code=400,
            content={
                "accepted": False,
                "reason": "invalid_timestamp",
                "details": f"Invalid ISO-8601 delivered_at: '{body.delivered_at}'.",
            },
        )

    status, resp = app_state.context_store.put(
        scope=body.scope,
        context_id=body.context_id,
        version=body.version,
        payload=body.payload,
        delivered_at=body.delivered_at,
    )
    return JSONResponse(status_code=status, content=resp)
