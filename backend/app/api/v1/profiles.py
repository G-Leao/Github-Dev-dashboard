from datetime import UTC, date, datetime, timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_gh, read_limit, settings_dep
from app.api.serializers import iso, profile_out, repo_out
from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import get_session
from app.models import (
    ActivityEvent,
    ContributionDay,
    ProfileSnapshot,
    RepoLanguage,
    Repository,
    SearchHistory,
    User,
)
from app.services import analytics
from app.services.github_client import GitHubClient
from app.services.profile_review import review_profile
from app.services.sync_service import GRAPHQL_QUERY, SyncResult, ensure_profile

router = APIRouter(prefix="/profiles", tags=["profiles"], dependencies=[Depends(read_limit)])


async def load_profile(
    session: AsyncSession,
    gh: GitHubClient,
    settings: Settings,
    login: str,
    user: User | None = None,
    force: bool = False,
) -> SyncResult:
    result = await ensure_profile(session, gh, settings, login, force=force)
    # last_viewed_at serve para retenção (dias): gravar em toda leitura é um
    # commit por endpoint sem ganho. Só atualiza se estiver velho.
    viewed = result.profile.last_viewed_at
    if viewed is None or datetime.now(UTC) - viewed > timedelta(hours=1):
        result.profile.last_viewed_at = datetime.now(UTC)
        await session.commit()
    return result


def meta(result: SyncResult, gh: GitHubClient) -> dict:
    return {
        "synced_at": iso(result.profile.synced_at),
        "stale": result.stale,
        "rate": {"remaining": gh.rate.remaining, "limit": gh.rate.limit, "reset": gh.rate.reset},
    }


async def repos_of(session: AsyncSession, profile_id: int) -> list[Repository]:
    rows = await session.execute(
        select(Repository).where(Repository.profile_id == profile_id).order_by(Repository.pushed_at.desc().nullslast())
    )
    return list(rows.scalars())


async def bytes_map(session: AsyncSession, repo_ids: list[int]) -> dict[int, dict[str, int]]:
    if not repo_ids:
        return {}
    out: dict[int, dict[str, int]] = {}
    rows = await session.execute(select(RepoLanguage).where(RepoLanguage.repo_id.in_(repo_ids)))
    for row in rows.scalars():
        out.setdefault(row.repo_id, {})[row.language] = row.bytes
    return out


@router.get("/{login}")
async def get_profile(
    login: str,
    request: Request,
    force: bool = False,
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
    user: User | None = Depends(current_user),
):
    result = await load_profile(session, gh, settings, login, user, force=force and user is not None)
    if user:
        recent = (
            await session.execute(
                select(SearchHistory)
                .where(SearchHistory.user_id == user.id)
                .order_by(SearchHistory.searched_at.desc())
                .limit(1)
            )
        ).scalar_one_or_none()
        if (
            not recent
            or recent.profile_id != result.profile.id
            or datetime.now(UTC) - recent.searched_at > timedelta(minutes=1)
        ):
            session.add(SearchHistory(user_id=user.id, profile_id=result.profile.id))
            await session.commit()
    return {"profile": profile_out(result.profile), "meta": meta(result, gh)}


@router.get("/{login}/repos")
async def get_repos(
    login: str,
    include_forks: bool = True,
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    result = await load_profile(session, gh, settings, login)
    repos = await repos_of(session, result.profile.id)
    if not include_forks:
        repos = [r for r in repos if not r.is_fork]
    return {"items": [repo_out(r) for r in repos], "total": len(repos), "meta": meta(result, gh)}


@router.get("/{login}/overview")
async def overview(
    login: str,
    include_forks: bool = False,
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    result = await load_profile(session, gh, settings, login)
    p = result.profile
    repos = await repos_of(session, p.id)
    scoped = repos if include_forks else [r for r in repos if not r.is_fork]
    langs = analytics.language_stats(repos, await bytes_map(session, [r.id for r in repos]), include_forks)
    return {
        "profile": profile_out(p),
        "totals": {
            "public_repos": p.public_repos,
            "repos_loaded": len(repos),
            "repos_counted": len(scoped),
            "forks_excluded": 0 if include_forks else len(repos) - len(scoped),
            "stars": sum(r.stars for r in scoped),
            "followers": p.followers,
            "truncated": len(repos) < p.public_repos,
        },
        "languages": langs,
        "repos_by_year": analytics.repos_by_year(scoped),
        "top_repos": [repo_out(r) for r in analytics.top_repos(scoped)],
        "include_forks": include_forks,
        "meta": meta(result, gh),
    }


@router.get("/{login}/activity")
async def activity(
    login: str,
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    result = await load_profile(session, gh, settings, login)
    p = result.profile
    since = datetime.now(UTC) - timedelta(days=settings.retention_events_days)
    events = list(
        (
            await session.execute(
                select(ActivityEvent)
                .where(ActivityEvent.profile_id == p.id, ActivityEvent.created_at >= since)
                .order_by(ActivityEvent.created_at)
            )
        ).scalars()
    )
    cal_rows = (
        (await session.execute(select(ContributionDay).where(ContributionDay.profile_id == p.id))).scalars().all()
    )
    cal_days: dict[date, int] = {c.day: c.count for c in cal_rows}
    event_days: dict[date, int] = {}
    for e in events:
        event_days[e.created_at.date()] = event_days.get(e.created_at.date(), 0) + 1
    calendar = None
    if cal_days:
        calendar = {
            "basis": "contributions",
            "total": sum(cal_days.values()),
            "grid": analytics.calendar_grid(cal_days),
            "monthly": analytics.monthly_totals(cal_days),
        }
    base_days = cal_days or event_days
    return {
        "window": analytics.activity_window(events),
        "commits_by_repo": analytics.commits_by_repo(events),
        "grid": analytics.activity_grid(events),
        "grid_basis": "events",
        "calendar": calendar,
        "streaks": analytics.streaks(base_days),
        "consistency": analytics.consistency(base_days),
        "distributions": analytics.distributions([e.created_at for e in events]),
        "basis": "contributions" if cal_days else "events",
        "meta": meta(result, gh),
    }


@router.get("/{login}/history")
async def history(
    login: str,
    days: int = Query(180, ge=7, le=730),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    result = await load_profile(session, gh, settings, login)
    p = result.profile
    since = datetime.now(UTC).date() - timedelta(days=days)
    snaps = list(
        (
            await session.execute(
                select(ProfileSnapshot)
                .where(ProfileSnapshot.profile_id == p.id, ProfileSnapshot.snapshot_date >= since)
                .order_by(ProfileSnapshot.snapshot_date)
            )
        ).scalars()
    )
    repos = await repos_of(session, p.id)
    return {
        "snapshots": [
            {
                "date": s.snapshot_date.isoformat(),
                "followers": s.followers,
                "following": s.following,
                "public_repos": s.public_repos,
                "total_stars": s.total_stars,
                "languages": s.language_stats,
            }
            for s in snaps
        ],
        "milestones": analytics.milestones(snaps, repos, since),
        "first_snapshot": snaps[0].snapshot_date.isoformat() if snaps else None,
        "meta": meta(result, gh),
    }


@router.get("/{login}/review")
async def review(
    login: str,
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    result = await load_profile(session, gh, settings, login)
    repos = await repos_of(session, result.profile.id)
    pinned = None
    if gh.has_token:
        try:
            data = await gh.graphql(GRAPHQL_QUERY, {"login": result.profile.login}, ttl=settings.ttl_graphql)
            nodes = data.data["data"]["user"]["pinnedItems"]["nodes"]
            pinned = [n["name"] for n in nodes if n]
        except (AppError, KeyError, TypeError):
            pinned = None
    return {**review_profile(result.profile, repos, pinned), "meta": meta(result, gh)}
