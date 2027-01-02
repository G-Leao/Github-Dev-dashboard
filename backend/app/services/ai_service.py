"""Orquestra uma análise de IA: contexto no servidor, cache, cota, concorrência e streaming SSE."""

import asyncio
import hashlib
import json
import re
import secrets
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.db.session import session_scope
from app.models import ActivityEvent, AIAnalysis, ContributionDay, ProfileSnapshot, User
from app.services import context_builder as cb
from app.services.gemini import AIError, GeminiProvider
from app.services.prompts import PROMPT_VERSION, system_instruction
from app.services.repo_health import analyze_repo
from app.services.report_service import build_report
from app.services.sync_service import normalize_login

log = get_logger(__name__)
LOGIN_RE = r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$"
REPO_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9._-]{1,100}$")
Kind = Literal["chat", "profile_overview", "repo_review", "compare", "report"]


class Turn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class AskBody(BaseModel):
    login: str = Field(pattern=LOGIN_RE)
    kind: Kind = "chat"
    question: str | None = Field(default=None, max_length=2000)
    repo: str | None = Field(default=None, max_length=140)  # "dono/nome" (repo_review)
    other: str | None = Field(default=None, pattern=LOGIN_RE)  # compare
    period: Literal["month", "quarter"] = "month"  # report
    history: list[Turn] = Field(default_factory=list, max_length=6)

    @field_validator("repo")
    @classmethod
    def _repo(cls, v):
        if v is not None and not REPO_RE.match(v):
            raise ValueError("repo deve ter o formato dono/nome")
        return v


class Runtime:
    """Estado de concorrência por processo."""

    def __init__(self, settings: Settings):
        self.sem = asyncio.Semaphore(settings.ai_max_concurrency)
        self.busy: set[str] = set()
        self.inflight: dict[str, asyncio.Event] = {}


def runtime(app, settings: Settings) -> Runtime:
    rt = getattr(app.state, "ai_rt", None)
    if rt is None:
        rt = app.state.ai_rt = Runtime(settings)
    return rt


def provider(app, settings: Settings) -> GeminiProvider:
    p = getattr(app.state, "ai_provider", None)
    if p is None:
        p = app.state.ai_provider = GeminiProvider(settings)
    return p


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def load_inputs(session: AsyncSession, profile, settings: Settings):
    since = datetime.now(UTC) - timedelta(days=settings.retention_events_days)
    events = list(
        (
            await session.execute(
                select(ActivityEvent).where(ActivityEvent.profile_id == profile.id, ActivityEvent.created_at >= since)
            )
        ).scalars()
    )
    cal = {
        c.day: c.count
        for c in (
            await session.execute(select(ContributionDay).where(ContributionDay.profile_id == profile.id))
        ).scalars()
    }
    snaps = list(
        (
            await session.execute(
                select(ProfileSnapshot)
                .where(ProfileSnapshot.profile_id == profile.id)
                .order_by(ProfileSnapshot.snapshot_date)
            )
        ).scalars()
    )
    return events, cal, snaps


async def profile_ctx(session, gh, settings, login: str, question: str):
    from app.api.v1.profiles import bytes_map, load_profile, repos_of

    result = await load_profile(session, gh, settings, login)
    p = result.profile
    repos = await repos_of(session, p.id)
    events, cal, snaps = await load_inputs(session, p, settings)
    ctx = cb.profile_context(
        p, repos, events, await bytes_map(session, [r.id for r in repos]), snaps, dict(cal), question
    )
    return p, repos, events, cal, snaps, ctx, cb.data_version(p, repos, len(events))


async def build_context(session, gh, settings, body: AskBody, question: str) -> dict:
    """Devolve context_json, hash da versão dos dados, profile_id e repo_id."""
    login = normalize_login(body.login)
    if body.kind == "repo_review":
        if not body.repo:
            raise AppError("VALIDATION_ERROR", "Informe o repositório (dono/nome).", 422)
        owner, name = body.repo.split("/", 1)
        repo, details, _ = await analyze_repo(session, gh, settings, owner, name)
        return {
            "json": cb.to_json(cb.repo_context(repo, details)),
            "version": f"{repo.id}:{repo.pushed_at}:{details['analyzed_at']}",
            "profile_id": repo.profile_id,
            "repo_id": repo.id,
            "extra": repo.full_name if hasattr(repo, "full_name") else body.repo,
        }
    p, repos, events, cal, snaps, ctx, ver = await profile_ctx(session, gh, settings, login, question)
    if body.kind == "compare":
        if not body.other:
            raise AppError("VALIDATION_ERROR", "Informe o segundo perfil para comparar.", 422)
        if normalize_login(body.other) == login:
            raise AppError("VALIDATION_ERROR", "Informe dois perfis diferentes para comparar.", 422)
        _, _, _, _, _, ctx_b, ver_b = await profile_ctx(session, gh, settings, normalize_login(body.other), "")
        return {
            "json": cb.to_json(cb.compare_context(ctx, ctx_b)),
            "version": f"{ver}+{ver_b}",
            "profile_id": p.id,
            "repo_id": None,
            "extra": normalize_login(body.other),
        }
    if body.kind == "report":
        data = build_report(p, repos, events, snaps, dict(cal), body.period)
        data.pop("markdown", None)
        return {
            "json": cb.to_json({"relatorio": data, "perfil": ctx["perfil"]}),
            "version": f"{ver}:{data['end']}",
            "profile_id": p.id,
            "repo_id": None,
            "extra": body.period,
        }
    return {"json": cb.to_json(ctx), "version": ver, "profile_id": p.id, "repo_id": None, "extra": ""}


def cache_hash(body: AskBody, question: str, built: dict, settings: Settings) -> str:
    raw = "|".join(
        [
            normalize_login(body.login),
            body.kind,
            cb.normalize_question(question),
            built["version"],
            str(built["extra"]),
            settings.gemini_model,
        ]
    )
    return hashlib.sha256(raw.encode()).hexdigest()


def contents_for(body: AskBody, question: str) -> list[dict]:
    items = [{"role": "user" if t.role == "user" else "model", "parts": [{"text": t.content}]} for t in body.history]
    items.append({"role": "user", "parts": [{"text": question}]})
    return items


async def check_quota_and_charge(session: AsyncSession, user: User | None, settings: Settings) -> bool:
    """Reserva uma requisição da cota diária. Devolve True se houve cobrança."""
    if user is None:
        return False
    today = date.today()
    row = (
        await session.execute(
            text("SELECT tokens FROM ai_usage WHERE user_id = :u AND usage_date = :d"), {"u": user.id, "d": today}
        )
    ).first()
    if row and row[0] >= settings.ai_daily_tokens:
        raise _quota_error(settings)
    got = (
        await session.execute(
            text(
                "INSERT INTO ai_usage (user_id, usage_date, requests, tokens) VALUES (:u, :d, 1, 0) "
                "ON CONFLICT (user_id, usage_date) DO UPDATE SET requests = ai_usage.requests + 1 "
                "WHERE ai_usage.requests < :lim RETURNING requests"
            ),
            {"u": user.id, "d": today, "lim": settings.ai_daily_requests},
        )
    ).first()
    await session.commit()
    if got is None:
        raise _quota_error(settings)
    return True


def _quota_error(settings: Settings) -> AppError:
    tomorrow = datetime.combine(date.today() + timedelta(days=1), datetime.min.time())
    wait = max(60, int((tomorrow - datetime.now()).total_seconds()))
    return AppError(
        "AI_QUOTA",
        "Você atingiu o limite diário de análises de IA. Tente novamente amanhã.",
        429,
        headers={"Retry-After": str(wait)},
        extra={"limit": settings.ai_daily_requests},
    )


async def quota_status(session: AsyncSession, user: User | None, settings: Settings) -> dict:
    used = tokens = 0
    if user:
        row = (
            await session.execute(
                text("SELECT requests, tokens FROM ai_usage WHERE user_id = :u AND usage_date = :d"),
                {"u": user.id, "d": date.today()},
            )
        ).first()
        used, tokens = (row[0], row[1]) if row else (0, 0)
    return {
        "authenticated": user is not None,
        "allowed": user is not None or settings.ai_allow_anonymous,
        # Só o fato de haver chave (nunca o valor): o front mostra o resumo
        # sem IA de imediato em vez de esperar o clique falhar com 503.
        "configured": bool(settings.gemini_api_key),
        "model": settings.gemini_model,
        "requests_used": used,
        "requests_limit": settings.ai_daily_requests,
        "tokens_used": tokens,
        "tokens_limit": settings.ai_daily_tokens,
    }


async def find_cached(session: AsyncSession, kind: str, input_hash: str) -> AIAnalysis | None:
    return (
        await session.execute(
            select(AIAnalysis).where(
                AIAnalysis.kind == kind,
                AIAnalysis.input_hash == input_hash,
                AIAnalysis.prompt_version == PROMPT_VERSION,
                AIAnalysis.status == "ok",
            )
        )
    ).scalar_one_or_none()


async def stream_analysis(
    *,
    app,
    settings: Settings,
    body: AskBody,
    question: str,
    built: dict,
    input_hash: str,
    cacheable: bool,
    user: User | None,
    principal: str,
    charged: bool,
    rt: Runtime,
    held_inflight: bool,
) -> AsyncIterator[str]:
    """Gerador SSE. Assume que `principal` está em rt.busy e que o semáforo foi adquirido."""
    prov = provider(app, settings)
    system = system_instruction(body.kind, built["json"])
    parts: list[str] = []
    meta: dict = {}
    status, error_code = "ok", None
    try:
        yield sse("stage", {"name": "generating"})
        async for ev in prov.stream(system, contents_for(body, question)):
            if ev["type"] == "delta":
                parts.append(ev["text"])
                yield sse("delta", {"text": ev["text"]})
            else:
                meta = ev
        if meta.get("truncated"):
            status = "truncated"
    except AIError as exc:
        status, error_code = "error", exc.code
        yield sse("error", {"code": exc.code, "message": exc.message, "partial": bool("".join(parts))})
    except asyncio.CancelledError:
        status = "cancelled"
        await asyncio.shield(
            _persist(settings, body, question, built, input_hash, cacheable, user, status, None, parts, meta, charged)
        )
        _release(rt, input_hash, held_inflight)
        raise
    except Exception as exc:  # noqa: BLE001
        status, error_code = "error", "INTERNAL_ERROR"
        log.exception("ai_stream_failed", extra={"error_type": type(exc).__name__})
        yield sse(
            "error", {"code": "INTERNAL_ERROR", "message": "Erro interno ao gerar a análise.", "partial": bool(parts)}
        )
    finally:
        rt.busy.discard(principal)
        rt.sem.release()
    analysis_id = await _persist(
        settings, body, question, built, input_hash, cacheable, user, status, error_code, parts, meta, charged
    )
    _release(rt, input_hash, held_inflight)
    if status in ("ok", "truncated"):
        yield sse(
            "done",
            {
                "cached": False,
                "truncated": status == "truncated",
                "analysis_id": analysis_id,
                "tokens": {"in": meta.get("tokens_in"), "out": meta.get("tokens_out")},
                "latency_ms": meta.get("latency_ms"),
                "first_token_ms": meta.get("first_token_ms"),
                "model": meta.get("model"),
            },
        )


def _release(rt: Runtime, input_hash: str, held: bool) -> None:
    if held:
        ev = rt.inflight.pop(input_hash, None)
        if ev:
            ev.set()


async def _persist(
    settings, body, question, built, input_hash, cacheable, user, status, error_code, parts, meta, charged
):
    text_out = "".join(parts)
    stored_status = status
    # Respostas truncadas não entram no cache (índice único só para "ok").
    row_hash = input_hash if cacheable and status == "ok" else secrets.token_hex(32)
    try:
        async with session_scope() as s:
            row = AIAnalysis(
                user_id=user.id if user else None,
                profile_id=built["profile_id"],
                repo_id=built["repo_id"],
                kind=body.kind,
                input_hash=row_hash,
                prompt_version=PROMPT_VERSION,
                model=meta.get("model") or settings.gemini_model,
                status=stored_status,
                error_code=error_code,
                question=question[:1000],
                result=text_out or None,
                tokens_in=meta.get("tokens_in"),
                tokens_out=meta.get("tokens_out"),
                tokens_thinking=meta.get("tokens_thinking"),
                latency_ms=meta.get("latency_ms"),
                first_token_ms=meta.get("first_token_ms"),
                attempts=meta.get("attempts", 1),
            )
            s.add(row)
            await s.flush()
            if user and charged:
                used = (meta.get("tokens_in") or 0) + (meta.get("tokens_out") or 0)
                if status in ("error", "cancelled") and not text_out:
                    await s.execute(
                        text(
                            "UPDATE ai_usage SET requests = GREATEST(requests - 1, 0) WHERE user_id = :u AND usage_date = :d"
                        ),
                        {"u": user.id, "d": date.today()},
                    )
                elif used:
                    await s.execute(
                        text("UPDATE ai_usage SET tokens = tokens + :t WHERE user_id = :u AND usage_date = :d"),
                        {"t": used, "u": user.id, "d": date.today()},
                    )
            return row.id
    except Exception:  # noqa: BLE001
        log.exception("ai_persist_failed")
        return None
