"""Cliente da API do GitHub com cache em memória na frente do cache em PostgreSQL.

- Memória (LRU, limite configurável): acerto válido não toca banco nem GitHub.
  Entrada vencida fica guardada como reserva para ETag e *stale-if-error*.
- PostgreSQL (`github_cache`): sobrevive a reinícios/cold start; acerto válido
  no banco popula a memória. Falha ao ler/gravar o cache no banco não derruba
  a requisição quando há dado em memória ou resposta do GitHub.
- Requisições condicionais (ETag): um 304 renova só a validade, sem gastar o
  limite primário e sem fingir que o payload é novo (`fetched_at` não muda).
- TTL por recurso e *stale-if-error*: se o GitHub falhar ou o limite acabar,
  devolve o último dado conhecido e marca `stale`.
- Coalescing: pedidos idênticos simultâneos compartilham uma única chamada.
- Paginação completa de listas e consulta GraphQL (exige token).
"""

import asyncio
import hashlib
import json
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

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
class CacheEntry:
    payload: Any
    etag: str | None
    fetched_at: datetime
    expires_at: datetime

    def fresh(self, now: datetime) -> bool:
        return self.expires_at > now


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


class CacheStore(Protocol):
    """Persistência do cache (PostgreSQL em produção; substituível em testes)."""

    async def read(self, key: str) -> CacheEntry | None: ...

    async def write(self, key: str, entry: CacheEntry) -> None: ...

    async def touch(self, key: str, expires_at: datetime) -> None: ...


class PostgresCacheStore:
    async def read(self, key: str) -> CacheEntry | None:
        async with session_scope() as s:
            row = await s.get(GithubCache, key)
            if row is None:
                return None
            return CacheEntry(row.payload, row.etag, row.fetched_at, row.expires_at)

    async def write(self, key: str, entry: CacheEntry) -> None:
        values = {
            "cache_key": key,
            "etag": entry.etag,
            "payload": entry.payload,
            "fetched_at": entry.fetched_at,
            "expires_at": entry.expires_at,
        }
        stmt = insert(GithubCache).values(**values)
        stmt = stmt.on_conflict_do_update(
            index_elements=["cache_key"], set_={k: v for k, v in values.items() if k != "cache_key"}
        )
        async with session_scope() as s:
            await s.execute(stmt)

    async def touch(self, key: str, expires_at: datetime) -> None:
        # 304: o payload continua o mesmo; só a validade é renovada.
        async with session_scope() as s:
            row = await s.get(GithubCache, key)
            if row:
                row.expires_at = expires_at


class GitHubClient:
    def __init__(
        self,
        settings: Settings,
        http: httpx.AsyncClient | None = None,
        store: CacheStore | None = None,
    ):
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
        self._store = store or PostgresCacheStore()
        self._memory: OrderedDict[str, CacheEntry] = OrderedDict()
        self._memory_max = max(0, settings.cache_memory_max_entries)
        self._hits = 0
        self._misses = 0
        self._inflight: dict[str, asyncio.Task] = {}
        self.rate = RateState(authenticated=bool(settings.github_token))

    @property
    def has_token(self) -> bool:
        return bool(self.settings.github_token)

    async def aclose(self) -> None:
        await self._http.aclose()

    def cache_stats(self) -> dict:
        return {
            "memory_entries": len(self._memory),
            "memory_max_entries": self._memory_max,
            "memory_hits": self._hits,
            "memory_misses": self._misses,
        }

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

    # ---- cache em memória --------------------------------------------------------------

    def _memory_get(self, key: str) -> CacheEntry | None:
        entry = self._memory.get(key)
        if entry is not None:
            self._memory.move_to_end(key)
        return entry

    def _memory_put(self, key: str, entry: CacheEntry) -> None:
        if self._memory_max == 0:
            return
        self._memory[key] = entry
        self._memory.move_to_end(key)
        while len(self._memory) > self._memory_max:
            self._memory.popitem(last=False)

    # ---- internos --------------------------------------------------------------------

    async def _coalesced(self, key: str, factory) -> Fetched:
        task = self._inflight.get(key)
        if task is None:
            task = asyncio.create_task(factory())
            self._inflight[key] = task
            task.add_done_callback(lambda _t, k=key: self._inflight.pop(k, None))
        return await asyncio.shield(task)

    async def _store_read(self, key: str) -> CacheEntry | None:
        try:
            return await self._store.read(key)
        except Exception as exc:  # noqa: BLE001 - cache fora do ar não pode derrubar a leitura
            log.warning("github_cache_read_failed", extra={"error": type(exc).__name__})
            return None

    async def _store_write(self, key: str, entry: CacheEntry) -> None:
        try:
            await self._store.write(key, entry)
        except Exception as exc:  # noqa: BLE001 - a memória já guarda o dado
            log.warning("github_cache_write_failed", extra={"error": type(exc).__name__})

    async def _store_touch(self, key: str, expires_at: datetime) -> None:
        try:
            await self._store.touch(key, expires_at)
        except Exception as exc:  # noqa: BLE001
            log.warning("github_cache_touch_failed", extra={"error": type(exc).__name__})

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
        now = _now()
        cached = self._memory_get(key)
        if cached is not None and cached.fresh(now):
            self._hits += 1
            return Fetched(cached.payload, False, cached.fetched_at)
        self._misses += 1

        stored = await self._store_read(key)
        if stored is not None and stored.fresh(now):
            self._memory_put(key, stored)
            return Fetched(stored.payload, False, stored.fetched_at)
        if stored is not None and (cached is None or stored.fetched_at >= cached.fetched_at):
            cached = stored
            self._memory_put(key, stored)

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
            renewed = CacheEntry(cached.payload, cached.etag, cached.fetched_at, _now() + timedelta(seconds=ttl))
            self._memory_put(key, renewed)
            await self._store_touch(key, renewed.expires_at)
            return Fetched(renewed.payload, False, renewed.fetched_at)
        if status == 200:
            payload = response.json()
            if method == "POST" and isinstance(payload, dict) and payload.get("errors") and not payload.get("data"):
                if cached:
                    return Fetched(cached.payload, True, cached.fetched_at)
                raise GitHubUnavailable()
            fetched_at = _now()
            entry = CacheEntry(payload, response.headers.get("etag"), fetched_at, fetched_at + timedelta(seconds=ttl))
            self._memory_put(key, entry)
            await self._store_write(key, entry)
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
