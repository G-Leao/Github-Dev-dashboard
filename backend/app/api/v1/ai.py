import asyncio

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_gh, principal, settings_dep
from app.core.config import Settings
from app.core.errors import AppError
from app.core.rate_limit import enforce
from app.db.session import get_session
from app.models import User
from app.services import ai_service as svc
from app.services.github_client import GitHubClient
from app.services.prompts import CHAT_PRESETS, DEFAULT_QUESTIONS, PROMPT_VERSION

router = APIRouter(prefix="/ai", tags=["ai"])


@router.get("/presets")
async def presets():
    return {"questions": CHAT_PRESETS, "prompt_version": PROMPT_VERSION}


@router.get("/quota")
async def quota(
    session: AsyncSession = Depends(get_session),
    user: User | None = Depends(current_user),
    settings: Settings = Depends(settings_dep),
):
    return await svc.quota_status(session, user, settings)


@router.post("/ask")
async def ask(
    body: svc.AskBody,
    request: Request,
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    user: User | None = Depends(current_user),
    settings: Settings = Depends(settings_dep),
):
    if user is None and not settings.ai_allow_anonymous:
        raise AppError("AUTH_REQUIRED", "Entre na sua conta para usar a análise com IA.", 401)
    who = principal(request, user, settings)
    enforce(f"ai:{who}", settings.rate_limit_ai_per_minute)

    question = (body.question or "").strip() or DEFAULT_QUESTIONS.get(body.kind, "")
    if body.kind == "chat" and not question:
        raise AppError("VALIDATION_ERROR", "Escreva uma pergunta.", 422)
    if len(question) > settings.ai_max_question_chars:
        raise AppError("VALIDATION_ERROR", f"A pergunta pode ter até {settings.ai_max_question_chars} caracteres.", 422)

    built = await svc.build_context(session, gh, settings, body, question)
    cacheable = not body.history
    input_hash = svc.cache_hash(body, question, built, settings)
    rt = svc.runtime(request.app, settings)

    if cacheable:
        cached = await svc.find_cached(session, body.kind, input_hash)
        if cached is None and input_hash in rt.inflight:
            try:
                await asyncio.wait_for(rt.inflight[input_hash].wait(), settings.ai_total_timeout)
            except (TimeoutError, KeyError):
                pass
            session.expire_all()
            cached = await svc.find_cached(session, body.kind, input_hash)
        if cached:
            result = cached.result or ""

            async def replay():
                yield svc.sse("stage", {"name": "cache"})
                yield svc.sse("delta", {"text": result})
                yield svc.sse(
                    "done",
                    {
                        "cached": True,
                        "truncated": False,
                        "analysis_id": cached.id,
                        "created_at": cached.created_at.isoformat(),
                        "model": cached.model,
                    },
                )

            return StreamingResponse(replay(), media_type="text/event-stream", headers=_sse_headers())

    if not settings.gemini_api_key:
        raise AppError("NO_API_KEY", "Chave da IA não configurada no servidor.", 503)
    if who in rt.busy:
        raise AppError("AI_BUSY", "Você já tem uma análise em andamento. Aguarde ela terminar.", 429)
    try:
        await asyncio.wait_for(rt.sem.acquire(), 2.0)
    except TimeoutError:
        raise AppError(
            "AI_OVERLOADED",
            "Muitas análises em andamento. Tente novamente em instantes.",
            503,
            headers={"Retry-After": "5"},
        ) from None
    held = False
    try:
        rt.busy.add(who)
        charged = await svc.check_quota_and_charge(session, user, settings)
        if cacheable and input_hash not in rt.inflight:
            rt.inflight[input_hash] = asyncio.Event()
            held = True
    except BaseException:
        rt.busy.discard(who)
        rt.sem.release()
        raise

    gen = svc.stream_analysis(
        app=request.app,
        settings=settings,
        body=body,
        question=question,
        built=built,
        input_hash=input_hash,
        cacheable=cacheable,
        user=user,
        principal=who,
        charged=charged,
        rt=rt,
        held_inflight=held,
    )
    return StreamingResponse(gen, media_type="text/event-stream", headers=_sse_headers())


def _sse_headers() -> dict:
    return {"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"}
