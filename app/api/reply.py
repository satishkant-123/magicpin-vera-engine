from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.schemas import ReplyRequest
from app.state import app_state


router = APIRouter(prefix="/v1", tags=["reply"])


@router.post("/reply")
async def reply(body: ReplyRequest) -> JSONResponse:
    status, resp = app_state.reply_engine.handle_reply(body)
    return JSONResponse(status_code=status, content=resp)
