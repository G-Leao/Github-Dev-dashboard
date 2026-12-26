"""Sincroniza perfil, repositórios, eventos, calendário e idiomas do GitHub no PostgreSQL."""

import asyncio
import re
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.models import (
    ActivityEvent,
    ContributionDay,
    GithubProfile,
    ProfileSnapshot,
    RepoLanguage,
    Repository,
    RepoSnapshot,
)
from app.services import analytics
from app.services.github_client import Fetched, GitHubClient

log = get_logger(__name__)

LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection { contributionCalendar { weeks { contributionDays { date contributionCount } } } }
    pinnedItems(first: 6, types: REPOSITORY) { nodes { ... on Repository { databaseId name } } }
    repositories(first: 100, ownerAffiliations: OWNER, orderBy: {field: PUSHED_AT, direction: DESC}) {
      nodes { databaseId languages(first: 12, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
  }
}
"""


def normalize_login(login: str) -> str:
    login = (login or "").strip()
    if not LOGIN_RE.match(login) or "--" in login:
        raise AppError("INVALID_LOGIN", "Nome de usuário do GitHub inválido.", 422)
    return login.lower()


def parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def push_commit_count(payload: dict | None) -> int:
    p = payload or {}
    commits = p.get("commits")
    if isinstance(commits, list):
        return len(commits)
    return p.get("distinct_size") or p.get("size") or 1


@dataclass
class SyncResult:
    profile: GithubProfile
    stale: bool


def _repo_values(profile_id: int, r: dict) -> dict:
    return {
        "id": r["id"],
        "profile_id": profile_id,
        "name": r["name"],
        "full_name": r["full_name"],
        "description": r.get("description"),
        "language": r.get("language"),
        "topics": r.get("topics") or [],
        "stars": r.get("stargazers_count", 0),
        "forks": r.get("forks_count", 0),
        "open_issues": r.get("open_issues_count", 0),
        "size_kb": r.get("size", 0),
        "is_fork": bool(r.get("fork")),
        "is_archived": bool(r.get("archived")),
        "homepage": r.get("homepage") or None,
        "html_url": r.get("html_url"),
        "default_branch": r.get("default_branch"),
        "created_at_gh": parse_dt(r.get("created_at")),
        "pushed_at": parse_dt(r.get("pushed_at")),
        "updated_at_gh": parse_dt(r.get("updated_at")),
        "synced_at": datetime.now(UTC),
    }


# Uma sincronização por login de cada vez: sem isso, dois lados da comparação
# de repositórios do mesmo dono (ou duas requisições simultâneas do mesmo
# perfil) disputam o insert do perfil e um deles quebra em violação de
# unicidade. Quem espera relê o perfil já sincronizado ao entrar.
_sync_locks: dict[str, asyncio.Lock] = {}


async def ensure_profile(
    session: AsyncSession, gh: GitHubClient, settings: Settings, login: str, force: bool = False
) -> SyncResult:
    key = normalize_login(login)
    lock = _sync_locks.setdefault(key, asyncio.Lock())
    async with lock:
        profile = (await session.execute(select(GithubProfile).where(GithubProfile.login == key))).scalar_one_or_none()
        if profile and profile.synced_at and not force:
            age = (datetime.now(UTC) - profile.synced_at).total_seconds()
            if age < settings.sync_min_interval:
                return SyncResult(profile, profile.stale)
        return await sync_profile(session, gh, settings, key, existing=profile)


async def _events_or_none(gh: GitHubClient, settings: Settings, key: str) -> Fetched | None:
    try:
        return await gh.get(f"/users/{key}/events/public", {"per_page": 100}, ttl=settings.ttl_events, what="Eventos")
    except AppError as exc:
        log.warning("events_unavailable", extra={"login": key, "code": exc.code})
        return None


async def _graphql_or_none(gh: GitHubClient, settings: Settings, key: str) -> Fetched | None:
    if not gh.has_token:
        return None
    try:
        return await gh.graphql(GRAPHQL_QUERY, {"login": key}, ttl=settings.ttl_graphql)
    except AppError as exc:
        log.warning("graphql_unavailable", extra={"login": key, "code": exc.code})
        return None


async def sync_profile(
    session: AsyncSession,
    gh: GitHubClient,
    settings: Settings,
    key: str,
    existing: GithubProfile | None = None,
) -> SyncResult:
    # Usuário primeiro: se não existir, não gastamos cota com o resto.
    user = await gh.get(f"/users/{key}", ttl=settings.ttl_profile, what="Usuário")
    repos, events, graphql = await asyncio.gather(
        gh.get_paginated(
            f"/users/{key}/repos", {"sort": "pushed", "type": "owner"}, ttl=settings.ttl_repos, what="Repositórios"
        ),
        _events_or_none(gh, settings, key),
        _graphql_or_none(gh, settings, key),
    )
    stale = user.stale or repos.stale or events is None or events.stale
    events_data = events.data if events else []

    u = user.data
    now = datetime.now(UTC)

    if existing is None:
        existing = (await session.execute(select(GithubProfile).where(GithubProfile.login == key))).scalar_one_or_none()
    # Nada novo desde a última sincronização: as tabelas já refletem estes
    # payloads, então reescrever perfil/repos/eventos/calendário/snapshots é
    # só custo. Só o marcador de sincronização (e o stale) é atualizado.
    # O snapshot do dia precisa existir, senão a sincronização completa roda
    # para gerá-lo.
    fetched_ats = [user.fetched_at, repos.fetched_at]
    if events:
        fetched_ats.append(events.fetched_at)
    if graphql:
        fetched_ats.append(graphql.fetched_at)
    if (
        existing is not None
        and existing.github_id == u["id"]
        and existing.synced_at is not None
        and all(fetched_at <= existing.synced_at for fetched_at in fetched_ats)
        and await session.get(ProfileSnapshot, (existing.id, now.date())) is not None
    ):
        existing.synced_at = now
        existing.stale = stale
        await session.commit()
        return SyncResult(existing, stale)
    values = {
        "github_id": u["id"],
        "login": key,
        "display_login": u["login"],
        "name": u.get("name"),
        "bio": u.get("bio"),
        "avatar_url": u.get("avatar_url"),
        "html_url": u.get("html_url"),
        "company": u.get("company"),
        "location": u.get("location"),
        "blog": u.get("blog") or None,
        "followers": u.get("followers", 0),
        "following": u.get("following", 0),
        "public_repos": u.get("public_repos", 0),
        "created_at_gh": parse_dt(u.get("created_at")),
        "synced_at": now,
        "stale": stale,
    }
    stmt = (
        insert(GithubProfile)
        .values(**values)
        .on_conflict_do_update(index_elements=["github_id"], set_={k: v for k, v in values.items() if k != "github_id"})
        .returning(GithubProfile.id)
    )
    profile_id = (await session.execute(stmt)).scalar_one()

    repo_rows = [_repo_values(profile_id, r) for r in repos.data]
    if repo_rows:
        stmt = insert(Repository).values(repo_rows)
        update_cols = {c: stmt.excluded[c] for c in repo_rows[0] if c != "id"}
        await session.execute(stmt.on_conflict_do_update(index_elements=["id"], set_=update_cols))

    event_rows = [
        {
            "github_event_id": str(e["id"]),
            "profile_id": profile_id,
            "type": e["type"],
            "repo_full_name": (e.get("repo") or {}).get("name"),
            "created_at": parse_dt(e["created_at"]),
            "commit_count": push_commit_count(e.get("payload")) if e["type"] == "PushEvent" else 0,
        }
        for e in events_data
    ]
    if event_rows:
        await session.execute(
            insert(ActivityEvent).values(event_rows).on_conflict_do_nothing(index_elements=["github_event_id"])
        )

    if graphql:
        await _apply_graphql(session, graphql, profile_id)

    await _snapshot(session, profile_id, u, now.date())
    await session.commit()

    profile = await session.get(GithubProfile, profile_id)
    assert profile is not None
    return SyncResult(profile, stale)


async def _apply_graphql(session, result: Fetched, profile_id) -> None:
    data = ((result.data or {}).get("data") or {}).get("user")
    if not data:
        return
    weeks = data["contributionsCollection"]["contributionCalendar"]["weeks"]
    day_rows = [
        {"profile_id": profile_id, "day": date.fromisoformat(d["date"]), "count": d["contributionCount"]}
        for w in weeks
        for d in w["contributionDays"]
    ]
    if day_rows:
        stmt = insert(ContributionDay).values(day_rows)
        await session.execute(
            stmt.on_conflict_do_update(index_elements=["profile_id", "day"], set_={"count": stmt.excluded.count})
        )
    lang_rows = []
    for node in data["repositories"]["nodes"]:
        for edge in node["languages"]["edges"]:
            lang_rows.append({"repo_id": node["databaseId"], "language": edge["node"]["name"], "bytes": edge["size"]})
    if lang_rows:
        known = set((await session.execute(select(Repository.id).where(Repository.profile_id == profile_id))).scalars())
        lang_rows = [r for r in lang_rows if r["repo_id"] in known]
        if lang_rows:
            stmt = insert(RepoLanguage).values(lang_rows)
            await session.execute(
                stmt.on_conflict_do_update(index_elements=["repo_id", "language"], set_={"bytes": stmt.excluded.bytes})
            )


async def _snapshot(session, profile_id: int, u: dict, today: date) -> None:
    repos = (await session.execute(select(Repository).where(Repository.profile_id == profile_id))).scalars().all()
    langs = analytics.language_stats(list(repos))
    p_values = {
        "profile_id": profile_id,
        "snapshot_date": today,
        "followers": u.get("followers", 0),
        "following": u.get("following", 0),
        "public_repos": u.get("public_repos", 0),
        "total_stars": sum(r.stars for r in repos),
        "language_stats": langs["items"],
    }
    stmt = insert(ProfileSnapshot).values(**p_values)
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=["profile_id", "snapshot_date"],
            set_={k: v for k, v in p_values.items() if k not in ("profile_id", "snapshot_date")},
        )
    )
    if repos:
        rows = [
            {
                "repo_id": r.id,
                "snapshot_date": today,
                "stars": r.stars,
                "forks": r.forks,
                "open_issues": r.open_issues,
                "size_kb": r.size_kb,
            }
            for r in repos
        ]
        stmt = insert(RepoSnapshot).values(rows)
        await session.execute(
            stmt.on_conflict_do_update(
                index_elements=["repo_id", "snapshot_date"],
                set_={c: stmt.excluded[c] for c in ("stars", "forks", "open_issues", "size_kb")},
            )
        )
