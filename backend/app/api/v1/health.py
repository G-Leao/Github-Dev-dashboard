from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_gh, settings_dep
from app.core.config import Settings
from app.core.errors import AppError
from app.core.rate_limit import enforce
from app.core.security import client_ip
from app.db.session import get_session

router = APIRouter(tags=["health"])


@router.get("/health")
async def health():
    return {"status": "ok"}


@router.get("/ready")
async def ready(
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(settings_dep),
):
    enforce(f"ready:{client_ip(request, settings)}", 60)
    try:
        await session.execute(text("select 1"))
    except Exception as exc:
        raise AppError("NOT_READY", "Banco de dados indisponível.", 503) from exc
    return {"status": "ready"}


@router.get("/rate-limit")
async def rate_limit(request: Request, settings: Settings = Depends(settings_dep)):
    # Só a cota pública do GitHub; estatísticas internas do cache e o fato de
    # haver token no servidor não são expostos sem autenticação.
    enforce(f"rate-limit:{client_ip(request, settings)}", 60)
    rate = get_gh(request).rate
    return {"github": {"limit": rate.limit, "remaining": rate.remaining, "reset": rate.reset}}
