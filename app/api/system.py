from __future__ import annotations

import time
from typing import Optional

from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse

from app.config import settings
from app.schemas import HealthResponse, MetadataResponse, TeardownResponse
from app.state import app_state


router = APIRouter(prefix="/v1", tags=["system"])


@router.get("/healthz", response_model=HealthResponse)
async def healthz() -> HealthResponse:
    return HealthResponse(
        status="ok",
        uptime_seconds=int(time.monotonic() - app_state.start_monotonic),
        contexts_loaded=app_state.context_store.counts(),
    )


@router.get("/metadata", response_model=MetadataResponse)
async def metadata() -> MetadataResponse:
    return MetadataResponse(
        team_name=settings.team_name,
        team_members=settings.team_members,
        model=settings.model_name,
        approach=settings.approach,
        contact_email=settings.contact_email,
        version=settings.version,
        submitted_at=settings.submitted_at,
    )


@router.post("/teardown", response_model=TeardownResponse)
async def teardown(x_teardown_token: Optional[str] = Header(default=None)):
    if settings.teardown_token and x_teardown_token != settings.teardown_token:
        return JSONResponse(
            status_code=403,
            content={"accepted": False, "reason": "forbidden", "details": "Invalid teardown token."},
        )
    cleared = app_state.reset()
    return TeardownResponse(status="wiped", cleared=cleared)
