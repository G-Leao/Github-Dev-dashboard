"""Contas: e-mail e senha (hash Argon2), login com GitHub (OAuth, opcional) e sessões em cookie HttpOnly.

O token do GitHub é usado só para ler o perfil no callback e NÃO é armazenado.
O login por cookie sem senha (`dev-login`) existe apenas em desenvolvimento e testes.
"""

import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, require_user, settings_dep
from app.core.config import Settings
from app.core.errors import AppError
from app.core.legal import LEGAL_VERSION
from app.core.rate_limit import enforce
from app.core.security import (
    SESSION_COOKIE,
    STATE_COOKIE,
    check_csrf,
    clear_cookie,
    client_ip,
    hash_password,
    hash_token,
    new_token,
    set_cookie,
    verify_password,
)
from app.db.session import get_session
from app.models import Session as UserSession
from app.models import User

router = APIRouter(prefix="/auth", tags=["auth"])

EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")


def user_out(u: User) -> dict:
    return {
        "id": u.id,
        "login": u.login,
        "name": u.name,
        "email": u.email,
        "avatar_url": u.avatar_url,
        "providers": [
            p
            for p, ok in (("email", bool(u.password_hash)), ("github", u.github_id is not None and u.github_id > 0))
            if ok
        ],
        "created_at": u.created_at.isoformat() if u.created_at else None,
        "preferences": u.preferences or {},
        "legal_version": u.legal_version,
        "legal_accepted_at": u.legal_accepted_at.isoformat() if u.legal_accepted_at else None,
        "legal_current_version": LEGAL_VERSION,
    }


async def _start_session(session: AsyncSession, user: User, settings: Settings, response) -> None:
    token = new_token()
    ttl = timedelta(days=settings.session_ttl_days)
    session.add(UserSession(token_hash=hash_token(token), user_id=user.id, expires_at=datetime.now(UTC) + ttl))
    await session.commit()
    set_cookie(response, settings, SESSION_COOKIE, token, int(ttl.total_seconds()))


async def _upsert_github_user(session: AsyncSession, github_id: int, login: str, name, avatar) -> User:
    values = {
        "github_id": github_id,
        "login": login,
        "name": name,
        "avatar_url": avatar,
        "last_seen_at": datetime.now(UTC),
    }
    stmt = (
        insert(User)
        .values(**values)
        .on_conflict_do_update(index_elements=["github_id"], set_={k: v for k, v in values.items() if k != "github_id"})
        .returning(User)
    )
    user = (await session.execute(stmt)).scalar_one()
    await session.commit()
    return user


class Credentials(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("E-mail inválido.")
        return v


class Register(Credentials):
    password: str = Field(min_length=8, max_length=128)
    name: str | None = Field(default=None, max_length=60)
    accept_legal: bool = False
    legal_version: str | None = Field(default=None, max_length=32)


def require_legal_acceptance(accept_legal: bool, legal_version: str | None) -> None:
    if not accept_legal or legal_version != LEGAL_VERSION:
        raise AppError(
            "LEGAL_ACCEPTANCE_REQUIRED",
            "Para continuar, aceite a Política de Privacidade e os Termos de Uso vigentes.",
            422,
        )


@router.get("/config")
async def auth_config(settings: Settings = Depends(settings_dep)):
    return {
        "github": settings.oauth_enabled,
        "dev_login": bool(settings.dev_login_enabled),
        "legal_version": LEGAL_VERSION,
    }


@router.post("/register")
async def register(
    body: Register,
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(settings_dep),
):
    check_csrf(request, settings)
    enforce(f"register:{client_ip(request, settings)}", 10)
    require_legal_acceptance(body.accept_legal, body.legal_version)
    user = User(
        email=body.email,
        password_hash=hash_password(body.password),
        login=re.sub(r"[^A-Za-z0-9_.-]", "", body.email.split("@")[0])[:39] or "usuario",
        name=(body.name or "").strip() or None,
        legal_accepted_at=datetime.now(UTC),
        legal_version=LEGAL_VERSION,
    )
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise AppError("EMAIL_TAKEN", "Este e-mail já tem cadastro.", 409) from None
    await session.refresh(user)
    response = JSONResponse({"user": user_out(user)}, status_code=201)
    await _start_session(session, user, settings, response)
    return response


@router.post("/login")
async def password_login(
    body: Credentials,
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(settings_dep),
):
    check_csrf(request, settings)
    enforce(f"login-ip:{client_ip(request, settings)}", 20)
    enforce(f"login-email:{body.email}", 8)
    user = (await session.execute(select(User).where(User.email == body.email))).scalar_one_or_none()
    if not verify_password(body.password, user.password_hash if user else None):
        raise AppError("INVALID_CREDENTIALS", "E-mail ou senha incorretos.", 401)
    user.last_seen_at = datetime.now(UTC)
    response = JSONResponse({"user": user_out(user)})
    await _start_session(session, user, settings, response)
    return response


class ProfileUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=60)


@router.patch("/profile")
async def update_profile(
    body: ProfileUpdate, session: AsyncSession = Depends(get_session), user: User = Depends(require_user)
):
    user.name = (body.name or "").strip() or None
    await session.commit()
    return {"user": user_out(user)}


class LegalAcceptance(BaseModel):
    accept_legal: bool = False
    legal_version: str | None = Field(default=None, max_length=32)


@router.post("/legal-acceptance")
async def accept_legal(
    body: LegalAcceptance, session: AsyncSession = Depends(get_session), user: User = Depends(require_user)
):
    """Registra o aceite da versão vigente para contas antigas e login com GitHub."""
    require_legal_acceptance(body.accept_legal, body.legal_version)
    user.legal_accepted_at = datetime.now(UTC)
    user.legal_version = LEGAL_VERSION
    await session.commit()
    return {"user": user_out(user)}


class PasswordChange(BaseModel):
    current: str = Field(max_length=128)
    new: str = Field(min_length=8, max_length=128)


@router.post("/password")
async def change_password(
    body: PasswordChange,
    request: Request,
    session: AsyncSession = Depends(get_session),
    user: User = Depends(require_user),
):
    enforce(f"pwd:{user.id}", 5)
    if not user.password_hash:
        raise AppError("NO_PASSWORD", "Esta conta entra pelo GitHub e não tem senha.", 400)
    if not verify_password(body.current, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "A senha atual está incorreta.", 401)
    user.password_hash = hash_password(body.new)
    keep = hash_token(request.cookies.get(SESSION_COOKIE, ""))
    # Encerra as outras sessões; a atual continua.
    await session.execute(delete(UserSession).where(UserSession.user_id == user.id, UserSession.token_hash != keep))
    await session.commit()
    return {"ok": True}


@router.get("/github")
async def github_login(request: Request, settings: Settings = Depends(settings_dep)):
    if not settings.oauth_enabled:
        raise AppError("OAUTH_NOT_CONFIGURED", "Login com GitHub não está configurado no servidor.", 501)
    enforce(f"auth:{client_ip(request, settings)}", 20)
    state = secrets.token_urlsafe(24)
    params = {
        "client_id": settings.github_client_id,
        "scope": "read:user",
        "state": state,
        "redirect_uri": f"{settings.api_public_url.rstrip('/')}/api/v1/auth/github/callback",
        "allow_signup": "true",
    }
    response = RedirectResponse(f"https://github.com/login/oauth/authorize?{urlencode(params)}", 302)
    set_cookie(response, settings, STATE_COOKIE, state, 600)
    return response


@router.get("/github/callback")
async def github_callback(
    request: Request,
    code: str = "",
    state: str = "",
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(settings_dep),
):
    enforce(f"auth-callback:{client_ip(request, settings)}", 20)
    if len(code) > 512 or len(state) > 256:
        raise AppError("OAUTH_STATE_INVALID", "Falha na validação do login. Tente de novo.", 400)
    expected = request.cookies.get(STATE_COOKIE)
    if not settings.oauth_enabled or not code or not expected or not secrets.compare_digest(expected, state):
        raise AppError("OAUTH_STATE_INVALID", "Falha na validação do login. Tente de novo.", 400)
    async with httpx.AsyncClient(timeout=10) as http:
        try:
            tok = await http.post(
                "https://github.com/login/oauth/access_token",
                data={
                    "client_id": settings.github_client_id,
                    "client_secret": settings.github_client_secret,
                    "code": code,
                },
                headers={"Accept": "application/json"},
            )
            access = tok.json().get("access_token")
            if not access:
                raise AppError("OAUTH_FAILED", "O GitHub recusou o código de login.", 400)
            me = await http.get(
                f"{settings.github_api_url}/user",
                headers={"Authorization": f"Bearer {access}", "Accept": "application/vnd.github+json"},
            )
            me.raise_for_status()
        except httpx.HTTPError as exc:
            raise AppError("OAUTH_FAILED", "Não foi possível concluir o login com o GitHub.", 502) from exc
    data = me.json()
    user = await _upsert_github_user(session, data["id"], data["login"], data.get("name"), data.get("avatar_url"))
    response = RedirectResponse(settings.frontend_origin, 302)
    await _start_session(session, user, settings, response)
    clear_cookie(response, settings, STATE_COOKIE)
    return response


class DevLogin(BaseModel):
    login: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}$")


@router.post("/dev-login")
async def dev_login(
    body: DevLogin,
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(settings_dep),
):
    """Somente desenvolvimento: cria uma sessão sem senha."""
    check_csrf(request, settings)
    if not settings.dev_login_enabled:
        raise AppError("NOT_FOUND", "Recurso não encontrado.", 404)
    fake_id = -int(hashlib.sha1(body.login.lower().encode()).hexdigest()[:12], 16)
    user = await _upsert_github_user(session, fake_id, body.login, None, None)
    response = JSONResponse({"user": user_out(user)})
    await _start_session(session, user, settings, response)
    return response


@router.post("/logout")
async def logout(
    request: Request,
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(settings_dep),
    _: User | None = Depends(current_user),
):
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        await session.execute(delete(UserSession).where(UserSession.token_hash == hash_token(token)))
        await session.commit()
    response = JSONResponse({"ok": True})
    clear_cookie(response, settings, SESSION_COOKIE)
    return response


@router.get("/me")
async def me(user: User | None = Depends(current_user)):
    return {"user": user_out(user) if user else None}
