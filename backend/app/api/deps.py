"""Dependências compartilhadas dos routers: sessão, usuário atual, limites de uso."""

from datetime import UTC, datetime

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.rate_limit import enforce
from app.core.security import SESSION_COOKIE, check_csrf, client_ip, hash_token
from app.db.session import get_session
from app.models import Session as UserSession
from app.models import User
from app.services.github_client import GitHubClient


def settings_dep() -> Settings:
    return get_settings()


def get_gh(request: Request) -> GitHubClient:
    return request.app.state.gh


async def current_user(
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(settings_dep),
) -> User | None:
    check_csrf(request, settings)
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    row = (
        await session.execute(
            select(User)
            .join(UserSession, UserSession.user_id == User.id)
            .where(UserSession.token_hash == hash_token(token), UserSession.expires_at > datetime.now(UTC))
        )
    ).scalar_one_or_none()
    request.state.user = row
    return row


async def require_user(user: User | None = Depends(current_user)) -> User:
    if user is None:
        raise AppError("AUTH_REQUIRED", "Entre na sua conta para continuar.", 401)
    return user


def principal(request: Request, user: User | None, settings: Settings) -> str:
    return f"u:{user.id}" if user else f"ip:{client_ip(request, settings)}"


async def read_limit(
    request: Request, user: User | None = Depends(current_user), settings: Settings = Depends(settings_dep)
) -> None:
    enforce(f"read:{principal(request, user, settings)}", settings.rate_limit_read_per_minute)


async def write_limit(
    request: Request, user: User | None = Depends(current_user), settings: Settings = Depends(settings_dep)
) -> None:
    enforce(f"write:{principal(request, user, settings)}", settings.rate_limit_write_per_minute)
