"""Sessões opacas, cookies e proteção CSRF por verificação de origem."""

import hashlib
import secrets
from urllib.parse import urlparse

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Request, Response

from app.core.config import Settings
from app.core.errors import AppError

SESSION_COOKIE = "devdash_session"
STATE_COOKIE = "devdash_oauth_state"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def client_ip(request: Request, settings: Settings) -> str:
    if settings.trust_proxy:
        forwarded = request.headers.get("x-forwarded-for")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def set_cookie(response: Response, settings: Settings, key: str, value: str, max_age: int) -> None:
    response.set_cookie(
        key,
        value,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        domain=settings.cookie_domain,
        path="/",
    )


def clear_cookie(response: Response, settings: Settings, key: str) -> None:
    response.delete_cookie(key, domain=settings.cookie_domain, path="/")


def _origin_of(url: str) -> str:
    parsed = urlparse(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def check_csrf(request: Request, settings: Settings) -> None:
    """Em métodos que alteram dados, exige Origin do front.

    Vale com cookie de sessão e também nas rotas de autenticação sem sessão
    (cadastro/login), para impedir login CSRF: um site de terceiros não pode
    autenticar o navegador da vítima em uma conta do atacante.
    """
    if request.method not in UNSAFE_METHODS:
        return
    if SESSION_COOKIE not in request.cookies and "/auth/" not in request.url.path:
        return
    origin = request.headers.get("origin")
    allowed = {_origin_of(settings.frontend_origin), _origin_of(settings.api_public_url)}
    if origin is None:
        site = request.headers.get("sec-fetch-site")
        if site in (None, "same-origin", "none"):
            return  # cliente que não é navegador de outro site (curl, testes)
        raise AppError("CSRF_BLOCKED", "Origem não permitida.", 403)
    if origin not in allowed:
        raise AppError("CSRF_BLOCKED", "Origem não permitida.", 403)


_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("senha-ficticia-para-igualar-o-tempo")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    """Verifica sempre um hash (mesmo para e-mail inexistente), para não revelar contas pelo tempo."""
    try:
        return _hasher.verify(hashed or _DUMMY_HASH, password) and hashed is not None
    except (VerificationError, InvalidHashError):
        return False
