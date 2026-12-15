from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api.context import router as context_router
from app.api.reply import router as reply_router
from app.api.system import router as system_router
from app.api.tick import router as tick_router
from app.config import settings


def create_app() -> FastAPI:
    application = FastAPI(
        title="Vera — Intelligent Merchant Growth Engine",
        version=settings.version,
        description="Deterministic, evidence-grounded merchant engagement engine for magicpin Vera AI Challenge.",
    )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=400,
            content={
                "accepted": False,
                "reason": "malformed_request",
                "details": str(exc.errors()[0].get("msg", "Malformed request")) if exc.errors() else "Malformed request",
            },
        )

    application.include_router(system_router)
    application.include_router(context_router)
    application.include_router(tick_router)
    application.include_router(reply_router)
    return application


app = create_app()
