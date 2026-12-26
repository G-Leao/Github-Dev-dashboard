from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_gh
from app.core.errors import AppError
from app.db.session import get_session

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/ready")
async def ready(session: AsyncSession = Depends(get_session)):
    try:
        await session.execute(text("select 1"))
    except Exception as exc:
        raise AppError("NOT_READY", "Banco de dados indisponível.", 503) from exc
    return {"status": "ready"}


@router.get("/rate-limit")
async def rate_limit(request: Request):
    rate = get_gh(request).rate
    return {
        "github": {
            "limit": rate.limit,
            "remaining": rate.remaining,
            "reset": rate.reset,
            "authenticated": rate.authenticated,
        },
        "cache": get_gh(request).cache_stats(),
    }
