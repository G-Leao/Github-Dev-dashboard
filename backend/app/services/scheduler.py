"""Jobs diários: sincronização dos perfis de interesse e limpeza por retenção."""

from datetime import UTC, datetime, timedelta

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from sqlalchemy import delete, exists, select

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.db.session import session_scope
from app.models import (
    ActivityEvent,
    AIAnalysis,
    Favorite,
    GithubCache,
    GithubProfile,
    Repository,
    SearchHistory,
    Watch,
)
from app.models import Session as UserSession
from app.services.github_client import GitHubClient
from app.services.sync_service import sync_profile

log = get_logger(__name__)


async def run_sync_job(gh: GitHubClient, settings: Settings) -> dict:
    """Atualiza (e gera o snapshot diário de) perfis observados ou vistos recentemente."""
    cutoff = datetime.now(UTC) - timedelta(days=settings.retention_profile_idle_days)
    async with session_scope() as s:
        watched = exists().where(Watch.profile_id == GithubProfile.id)
        logins = list(
            (
                await s.execute(
                    select(GithubProfile.login)
                    .where(watched | (GithubProfile.last_viewed_at >= cutoff))
                    .order_by(GithubProfile.last_viewed_at.desc())
                    .limit(settings.sync_max_profiles)
                )
            ).scalars()
        )
    ok = failed = 0
    for login in logins:
        try:
            async with session_scope() as s:
                await sync_profile(s, gh, settings, login)
            ok += 1
        except AppError as exc:
            failed += 1
            log.warning("sync_job_failed", extra={"login": login, "code": exc.code})
            if exc.code == "RATE_LIMIT":
                break  # sem cota no GitHub: interrompe e tenta amanhã
    log.info("sync_job_done", extra={"ok": ok, "failed": failed, "total": len(logins)})
    return {"ok": ok, "failed": failed, "total": len(logins)}


async def run_retention(settings: Settings) -> dict:
    now = datetime.now(UTC)
    out: dict[str, int] = {}
    async with session_scope() as s:
        r = await s.execute(
            delete(ActivityEvent).where(ActivityEvent.created_at < now - timedelta(days=settings.retention_events_days))
        )
        out["events"] = r.rowcount
        r = await s.execute(
            delete(AIAnalysis).where(AIAnalysis.created_at < now - timedelta(days=settings.retention_ai_days))
        )
        out["ai_analyses"] = r.rowcount
        r = await s.execute(delete(UserSession).where(UserSession.expires_at < now))
        out["sessions"] = r.rowcount
        r = await s.execute(delete(GithubCache).where(GithubCache.fetched_at < now - timedelta(days=7)))
        out["http_cache"] = r.rowcount
        r = await s.execute(delete(SearchHistory).where(SearchHistory.searched_at < now - timedelta(days=365)))
        out["search_history"] = r.rowcount
        # Perfis ociosos: só os que ninguém acompanha nem favoritou.
        idle = now - timedelta(days=settings.retention_profile_idle_days * 2)
        has_fav = exists().where(Favorite.repo_id == Repository.id, Repository.profile_id == GithubProfile.id)
        r = await s.execute(
            delete(GithubProfile).where(
                GithubProfile.last_viewed_at < idle,
                ~exists().where(Watch.profile_id == GithubProfile.id),
                ~has_fav,
            )
        )
        out["idle_profiles"] = r.rowcount
    log.info("retention_done", extra=out)
    return out


def start_scheduler(gh: GitHubClient, settings: Settings) -> AsyncIOScheduler:
    sched = AsyncIOScheduler(timezone="UTC")
    sched.add_job(
        run_sync_job, "cron", hour=5, minute=0, args=[gh, settings], id="sync", max_instances=1, coalesce=True
    )
    sched.add_job(
        run_retention, "cron", hour=5, minute=30, args=[settings], id="retention", max_instances=1, coalesce=True
    )
    sched.start()
    return sched
