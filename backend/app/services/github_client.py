"""Cliente da API do GitHub com cache em PostgreSQL.

- Requisições condicionais (ETag): um 304 renova o cache sem gastar o limite primário.
- TTL por recurso e *stale-if-error*: se o GitHub falhar ou o limite acabar, devolve o último dado.
- Coalescing: pedidos idênticos simultâneos compartilham uma única chamada.
- Paginação completa de listas e consulta GraphQL (exige token).
"""

import asyncio
import hashlib
import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy.dialects.postgresql import insert

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.db.session import session_scope
from app.models import GithubCache

log = get_logger(__name__)


class GitHubNotFound(AppError):
    def __init__(self, what: str = "Recurso"):
        super().__init__("NOT_FOUND", f"{what} não encontrado no GitHub.", 404)


class GitHubRateLimited(AppError):
    def __init__(self, reset: int | None = None):
        extra = {"reset": reset} if reset else {}
        super().__init__(
            "GITHUB_RATE_LIMIT",
            "Limite da API do GitHub atingido. Tente mais tarde.",
            429,
            extra=extra,
        )


class GitHubUnavailable(AppError):
    def __init__(self):
        super().__init__("GITHUB_UNAVAILABLE", "Não foi possível falar com o GitHub.", 502)


@dataclass
class Fetched:
    data: Any
    stale: bool
    fetched_at: datetime


@dataclass
class RateState:
    limit: int | None = None
    remaining: int | None = None
    reset: int | None = None
    authenticated: bool = False
    updated_at: float = field(default_factory=time.time)


def _now() -> datetime:
    return datetime.now(UTC)


def _key(method: str, path: str, params: dict | None) -> str:
    query = "&".join(f"{k}={v}" for k, v in sorted((params or {}).items()))
    raw = f"{method} {path}?{query}"
    if len(raw) > 480:
        raw = raw[:440] + "#" + hashlib.sha1(raw.encode()).hexdigest()[:16]
    return raw


class GitHubClient:
    def __init__(self, settings: Settings, http: httpx.AsyncClient | None = None):
        self.settings = settings
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "github-dev-dashboard",
        }
        if settings.github_token:
            headers["Authorization"] = f"Bearer {settings.github_token}"
        self._http = http or httpx.AsyncClient(
            base_url=settings.github_api_url,
            headers=headers,
            timeout=settings.github_timeout_seconds,
        )
        self._inflight: dict[str, asyncio.Task] = {}
        self.rate = RateState(authenticated=bool(settings.github_token))

    @property
    def has_token(self) -> bool:
        return bool(self.settings.github_token)

    async def aclose(self) -> None:
        await self._http.aclose()

    # ---- API pública -----------------------------------------------------------------

    async def get(self, path: str, params: dict | None = None, ttl: int = 900, what: str = "Recurso") -> Fetched:
        key = _key("GET", path, params)
        return await self._coalesced(key, lambda: self._load(key, "GET", path, params, None, ttl, what))

    async def get_paginated(
        self,
        path: str,
        params: dict | None = None,
        ttl: int = 1800,
        per_page: int = 100,
        what: str = "Recurso",
    ) -> Fetched:
        items: list = []
        stale = False
        fetched_at = _now()
        for page in range(1, self.settings.github_max_repo_pages + 1):
            result = await self.get(path, {**(params or {}), "per_page": per_page, "page": page}, ttl, what)
            stale = stale or result.stale
            fetched_at = min(fetched_at, result.fetched_at)
            items.extend(result.data)
            if len(result.data) < per_page:
                break
        return Fetched(items, stale, fetched_at)

    async def graphql(self, query: str, variables: dict, ttl: int | None = None) -> Fetched:
        if not self.has_token:
            raise AppError("GITHUB_TOKEN_REQUIRED", "A consulta GraphQL exige GITHUB_TOKEN.", 501)
        body = {"query": query, "variables": variables}
        digest = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:40]
        key = f"POST /graphql#{digest}"
        ttl = ttl or self.settings.ttl_graphql
        return await self._coalesced(key, lambda: self._load(key, "POST", "/graphql", None, body, ttl, "Perfil"))

    # ---- internos --------------------------------------------------------------------

    async def _coalesced(self, key: str, factory) -> Fetched:
        task = self._inflight.get(key)
        if task is None:
            task = asyncio.create_task(factory())
            self._inflight[key] = task
            task.add_done_callback(lambda _t, k=key: self._inflight.pop(k, None))
        return await asyncio.shield(task)

    async def _read_cache(self, key: str) -> GithubCache | None:
        async with session_scope() as s:
            return await s.get(GithubCache, key)

    async def _write_cache(self, key, etag, payload, ttl) -> datetime:
        now = _now()
        values = {
            "cache_key": key,
            "etag": etag,
            "payload": payload,
            "fetched_at": now,
            "expires_at": now + timedelta(seconds=ttl),
        }
        stmt = insert(GithubCache).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=["cache_key"], set_={k: v for k, v in values.items() if k != "cache_key"}
        )
        async with session_scope() as s:
            await s.execute(stmt)
        return now

    async def _touch_cache(self, key: str, ttl: int) -> datetime:
        now = _now()
        async with session_scope() as s:
            row = await s.get(GithubCache, key)
            if row:
                row.fetched_at = now
                row.expires_at = now + timedelta(seconds=ttl)
        return now

    def _track_rate(self, response: httpx.Response) -> None:
        h = response.headers
        if "x-ratelimit-remaining" in h:
            self.rate = RateState(
                limit=int(h.get("x-ratelimit-limit", 0)) or None,
                remaining=int(h["x-ratelimit-remaining"]),
                reset=int(h.get("x-ratelimit-reset", 0)) or None,
                authenticated=self.has_token,
            )

    async def _load(self, key, method, path, params, body, ttl, what) -> Fetched:
        cached = await self._read_cache(key)
        if cached and cached.expires_at > _now():
            return Fetched(cached.payload, False, cached.fetched_at)

        headers = {}
        if cached and cached.etag and method == "GET":
            headers["If-None-Match"] = cached.etag
        try:
            response = await self._http.request(method, path, params=params, json=body, headers=headers)
        except httpx.HTTPError as exc:
            log.warning("github_network_error", extra={"path": path, "error": type(exc).__name__})
            if cached:
                return Fetched(cached.payload, True, cached.fetched_at)
            raise GitHubUnavailable() from exc

        self._track_rate(response)
        status = response.status_code

        if status == 304 and cached:
            return Fetched(cached.payload, False, await self._touch_cache(key, ttl))
        if status == 200:
            payload = response.json()
            if method == "POST" and isinstance(payload, dict) and payload.get("errors") and not payload.get("data"):
                if cached:
                    return Fetched(cached.payload, True, cached.fetched_at)
                raise GitHubUnavailable()
            fetched_at = await self._write_cache(key, response.headers.get("etag"), payload, ttl)
            return Fetched(payload, False, fetched_at)
        if status == 404:
            raise GitHubNotFound(what)
        rate_limited = status == 429 or (status == 403 and response.headers.get("x-ratelimit-remaining") == "0")
        if rate_limited or status >= 500 or status == 403:
            if cached:
                return Fetched(cached.payload, True, cached.fetched_at)
            if rate_limited:
                reset = response.headers.get("x-ratelimit-reset")
                raise GitHubRateLimited(int(reset) if reset else None)
            raise GitHubUnavailable()
        log.warning("github_unexpected_status", extra={"path": path, "status": status})
        if cached:
            return Fetched(cached.payload, True, cached.fetched_at)
        raise GitHubUnavailable()
