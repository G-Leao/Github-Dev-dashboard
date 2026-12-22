import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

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
        yield
        if scheduler:
            scheduler.shutdown(wait=False)
        if getattr(app.state, "ai_provider", None):
            await app.state.ai_provider.aclose()
        await app.state.gh.aclose()
        await db.dispose()

    app = FastAPI(
        title="GitHub Dev Dashboard API",
        version="0.1.0",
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
        rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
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
        if settings.env == "production":
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    app.include_router(v1_router, prefix="/api/v1")
    return app


app = create_app()
