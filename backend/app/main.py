import asyncio
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1 import router as v1_router
from app.core.config import Settings, get_settings
from app.core.errors import install_error_handlers
from app.core.logging import get_logger, request_id_var, setup_logging
from app.db import session as db
from app.services.github_client import GitHubClient

log = get_logger("app.access")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    setup_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db.configure(settings.database_url)
        app.state.settings = settings
        app.state.gh = GitHubClient(settings)
        scheduler = None
        if settings.scheduler_enabled:
            from app.services.scheduler import start_scheduler

            scheduler = start_scheduler(app.state.gh, settings)
        retention_task = None
        if settings.retention_on_startup and not settings.scheduler_enabled:
            # Instâncias gratuitas dormem sem uso e o cron diário pode nunca
            # disparar; rodar a retenção ao acordar mantém os prazos da
            # política de privacidade sem depender de instância sempre ativa.
            from app.services.scheduler import run_retention

            async def _retention_once() -> None:
                try:
                    await run_retention(settings)
                except Exception:  # noqa: BLE001 - retenção não pode derrubar a API
                    log.exception("retention_on_startup_failed")

            retention_task = asyncio.create_task(_retention_once())
        yield
        if retention_task:
            retention_task.cancel()
        if scheduler:
            scheduler.shutdown(wait=False)
        if getattr(app.state, "ai_provider", None):
            await app.state.ai_provider.aclose()
        await app.state.gh.aclose()
        await db.dispose()

    app = FastAPI(
        title="GitHub Dev Dashboard API",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if settings.env != "production" else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.env != "production" else None,
    )
    install_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.frontend_origin],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Content-Type"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        incoming = request.headers.get("x-request-id") or ""
        rid = incoming if re.fullmatch(r"[A-Za-z0-9_-]{1,64}", incoming) else uuid.uuid4().hex[:16]
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            length = request.headers.get("content-length")
            if length and length.isdigit() and int(length) > 262_144:
                return JSONResponse(
                    {"error": {"code": "PAYLOAD_TOO_LARGE", "message": "Requisição muito grande.", "request_id": rid}},
                    status_code=413,
                )
        token = request_id_var.set(rid)
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            elapsed = round((time.perf_counter() - start) * 1000)
            log.info("request", extra={"method": request.method, "path": request.url.path, "duration_ms": elapsed})
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
            if any(request.url.path.startswith(f"/api/v1/{prefix}") for prefix in ("auth", "me", "ai")):
                # Sessão, dados da conta e análises não podem ficar em cache
                # compartilhado nem no navegador após o logout.
                response.headers["Cache-Control"] = "no-store"
        if settings.env == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    app.include_router(v1_router, prefix="/api/v1")
    return app


app = create_app()
