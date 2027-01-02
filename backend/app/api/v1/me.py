"""Dados pessoais do usuário logado: favoritos, buscas, lista de acompanhamento, preferências, conta."""

import re
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_gh, require_user, settings_dep, write_limit
from app.api.serializers import iso, repo_out
from app.api.v1.auth import user_out
from app.api.v1.profiles import load_profile
from app.core.config import Settings
from app.core.errors import AppError
from app.core.rate_limit import enforce
from app.core.security import SESSION_COOKIE, clear_cookie, verify_password
from app.db.session import get_session
from app.models import (
    AIAnalysis,
    AIUsage,
    Favorite,
    GithubProfile,
    Goal,
    ProfileSnapshot,
    Repository,
    SearchHistory,
    User,
    Watch,
)
from app.services.github_client import GitHubClient
from app.services.sync_service import normalize_login

router = APIRouter(prefix="/me", tags=["me"], dependencies=[Depends(write_limit)])

# ---- favoritos ---------------------------------------------------------------------------


class FavoriteBody(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class ImportItem(BaseModel):
    id: int
    html_url: str = Field(max_length=300)


class ImportBody(BaseModel):
    items: list[ImportItem] = Field(max_length=200)


@router.get("/favorites")
async def list_favorites(user: User = Depends(require_user), session: AsyncSession = Depends(get_session)):
    rows = await session.execute(
        select(Repository, Favorite, GithubProfile.display_login)
        .join(Favorite, Favorite.repo_id == Repository.id)
        .join(GithubProfile, GithubProfile.id == Repository.profile_id)
        .where(Favorite.user_id == user.id)
        .order_by(Favorite.created_at.desc())
    )
    return {
        "items": [
            {**repo_out(r), "owner": owner, "note": f.note, "favorited_at": iso(f.created_at)}
            for r, f, owner in rows.all()
        ]
    }


@router.put("/favorites/{repo_id}")
async def add_favorite(
    repo_id: int,
    body: FavoriteBody | None = None,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    if await session.get(Repository, repo_id) is None:
        raise AppError("NOT_FOUND", "Repositório desconhecido. Abra o perfil dele antes.", 404)
    stmt = insert(Favorite).values(user_id=user.id, repo_id=repo_id, note=body.note if body else None)
    await session.execute(
        stmt.on_conflict_do_update(index_elements=["user_id", "repo_id"], set_={"note": stmt.excluded.note})
        if body
        else stmt.on_conflict_do_nothing(index_elements=["user_id", "repo_id"])
    )
    await session.commit()
    return {"ok": True}


@router.delete("/favorites/{repo_id}")
async def remove_favorite(
    repo_id: int, user: User = Depends(require_user), session: AsyncSession = Depends(get_session)
):
    await session.execute(delete(Favorite).where(Favorite.user_id == user.id, Favorite.repo_id == repo_id))
    await session.commit()
    return {"ok": True}


@router.post("/favorites/import")
async def import_favorites(
    body: ImportBody,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    """Importa favoritos antigos do localStorage. Sincroniza (com cache) o dono de cada repositório."""
    pattern = re.compile(r"^https://github\.com/([A-Za-z0-9-]{1,39})/[^/]+$")
    owners: dict[str, list[int]] = {}
    for item in body.items:
        m = pattern.match(item.html_url)
        if m:
            owners.setdefault(m.group(1).lower(), []).append(item.id)
    if len(owners) > 10:
        raise AppError("IMPORT_TOO_LARGE", "Importe no máximo 10 donos de repositório por vez.", 422)
    imported, skipped = 0, 0
    for login, ids in owners.items():
        try:
            await load_profile(session, gh, settings, login)
        except AppError:
            skipped += len(ids)
            continue
        known = set((await session.execute(select(Repository.id).where(Repository.id.in_(ids)))).scalars())
        for rid in known:
            await session.execute(
                insert(Favorite)
                .values(user_id=user.id, repo_id=rid)
                .on_conflict_do_nothing(index_elements=["user_id", "repo_id"])
            )
        imported += len(known)
        skipped += len(ids) - len(known)
    await session.commit()
    return {"imported": imported, "skipped": skipped + len(body.items) - sum(len(v) for v in owners.values())}


# ---- buscas ------------------------------------------------------------------------------


@router.get("/searches")
async def searches(user: User = Depends(require_user), session: AsyncSession = Depends(get_session)):
    rows = await session.execute(
        select(GithubProfile.display_login, GithubProfile.avatar_url, func.max(SearchHistory.searched_at).label("last"))
        .join(SearchHistory, SearchHistory.profile_id == GithubProfile.id)
        .where(SearchHistory.user_id == user.id)
        .group_by(GithubProfile.id)
        .order_by(func.max(SearchHistory.searched_at).desc())
        .limit(20)
    )
    return {"items": [{"login": r[0], "avatar_url": r[1], "searched_at": iso(r[2])} for r in rows.all()]}


@router.delete("/searches")
async def clear_searches(user: User = Depends(require_user), session: AsyncSession = Depends(get_session)):
    await session.execute(delete(SearchHistory).where(SearchHistory.user_id == user.id))
    await session.commit()
    return {"ok": True}


# ---- lista de acompanhamento -------------------------------------------------------------


async def _latest_and_base(session, profile_id: int, since: date | None):
    snaps = list(
        (
            await session.execute(
                select(ProfileSnapshot)
                .where(ProfileSnapshot.profile_id == profile_id)
                .order_by(ProfileSnapshot.snapshot_date)
            )
        ).scalars()
    )
    if not snaps:
        return None, None
    latest = snaps[-1]
    base = next((s for s in snaps if since and s.snapshot_date >= since), snaps[0]) if since else snaps[0]
    return latest, base


@router.get("/watchlist")
async def watchlist(user: User = Depends(require_user), session: AsyncSession = Depends(get_session)):
    rows = await session.execute(
        select(GithubProfile, Watch)
        .join(Watch, Watch.profile_id == GithubProfile.id)
        .where(Watch.user_id == user.id)
        .order_by(Watch.created_at.desc())
    )
    items = []
    for p, w in rows.all():
        latest, base = await _latest_and_base(session, p.id, w.last_seen_date)
        changes = None
        if latest and base:
            changes = {
                "stars": latest.total_stars - base.total_stars,
                "followers": latest.followers - base.followers,
                "repos": latest.public_repos - base.public_repos,
                "since": base.snapshot_date.isoformat(),
            }
        items.append(
            {
                "login": p.display_login,
                "avatar_url": p.avatar_url,
                "name": p.name,
                "followers": p.followers,
                "public_repos": p.public_repos,
                "added_at": iso(w.created_at),
                "changes": changes,
            }
        )
    return {"items": items}


@router.put("/watchlist/{login}")
async def watch(
    login: str,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    count = (
        await session.execute(select(func.count()).select_from(Watch).where(Watch.user_id == user.id))
    ).scalar_one()
    result = await load_profile(session, gh, settings, normalize_login(login))
    if count >= 50:
        raise AppError("WATCHLIST_FULL", "Limite de 50 perfis acompanhados.", 422)
    await session.execute(
        insert(Watch)
        .values(user_id=user.id, profile_id=result.profile.id, last_seen_date=datetime.now(UTC).date())
        .on_conflict_do_nothing(index_elements=["user_id", "profile_id"])
    )
    await session.commit()
    return {"ok": True}


@router.post("/watchlist/{login}/seen")
async def watch_seen(login: str, user: User = Depends(require_user), session: AsyncSession = Depends(get_session)):
    p = (
        await session.execute(select(GithubProfile).where(GithubProfile.login == normalize_login(login)))
    ).scalar_one_or_none()
    if p:
        w = await session.get(Watch, (user.id, p.id))
        if w:
            w.last_seen_date = datetime.now(UTC).date()
            await session.commit()
    return {"ok": True}


@router.delete("/watchlist/{login}")
async def unwatch(login: str, user: User = Depends(require_user), session: AsyncSession = Depends(get_session)):
    p = (
        await session.execute(select(GithubProfile).where(GithubProfile.login == normalize_login(login)))
    ).scalar_one_or_none()
    if p:
        await session.execute(delete(Watch).where(Watch.user_id == user.id, Watch.profile_id == p.id))
        await session.commit()
    return {"ok": True}


# ---- preferências ------------------------------------------------------------------------

WIDGETS = ("profile", "stats", "repos_by_year", "languages")


class Preferences(BaseModel):
    default_login: Annotated[str | None, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9-]{0,38}$")] = None
    widgets: list[str] | None = Field(default=None, max_length=len(WIDGETS))
    include_forks: bool | None = None

    def validated(self) -> dict:
        if self.widgets is not None and (
            set(self.widgets) - set(WIDGETS) or len(set(self.widgets)) != len(self.widgets)
        ):
            raise AppError("VALIDATION_ERROR", f"widgets deve usar apenas: {', '.join(WIDGETS)}.", 422)
        return self.model_dump(exclude_none=True)


@router.get("/preferences")
async def get_preferences(user: User = Depends(require_user)):
    return {"preferences": user.preferences or {}, "available_widgets": list(WIDGETS)}


@router.put("/preferences")
async def put_preferences(
    body: Preferences, user: User = Depends(require_user), session: AsyncSession = Depends(get_session)
):
    db_user = await session.get(User, user.id)
    db_user.preferences = {**(db_user.preferences or {}), **body.validated()}
    await session.commit()
    return {"preferences": db_user.preferences}


# ---- conta (privacidade) -----------------------------------------------------------------


@router.get("/export")
async def export_data(user: User = Depends(require_user), session: AsyncSession = Depends(get_session)):
    """Exportação completa dos dados da conta (direito de acesso/portabilidade)."""
    enforce(f"export:{user.id}", 10)
    favs = await list_favorites(user, session)
    wl = await watchlist(user, session)
    # Histórico completo, sem o agrupamento nem o teto da tela de pesquisas.
    search_rows = (
        await session.execute(
            select(GithubProfile.display_login, SearchHistory.searched_at)
            .join(SearchHistory, SearchHistory.profile_id == GithubProfile.id)
            .where(SearchHistory.user_id == user.id)
            .order_by(SearchHistory.searched_at.desc())
        )
    ).all()
    goal_rows = (
        await session.execute(
            select(Goal, GithubProfile.display_login)
            .join(GithubProfile, GithubProfile.id == Goal.profile_id)
            .where(Goal.user_id == user.id)
            .order_by(Goal.created_at)
        )
    ).all()
    usage_rows = (
        await session.execute(select(AIUsage).where(AIUsage.user_id == user.id).order_by(AIUsage.usage_date))
    ).scalars()
    analyses = (
        await session.execute(
            select(AIAnalysis).where(AIAnalysis.user_id == user.id).order_by(AIAnalysis.created_at.desc())
        )
    ).scalars()
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "user": user_out(user),
        "legal_acceptance": {
            "version": user.legal_version,
            "accepted_at": iso(user.legal_accepted_at),
        },
        "preferences": user.preferences or {},
        "favorites": favs["items"],
        "searches": [{"login": login, "searched_at": iso(at)} for login, at in search_rows],
        "watchlist": wl["items"],
        "goals": [
            {
                "login": login,
                "metric": g.metric,
                "period": g.period,
                "target": g.target,
                "title": g.title,
                "created_at": iso(g.created_at),
            }
            for g, login in goal_rows
        ],
        "ai_usage": [
            {"date": u.usage_date.isoformat(), "requests": u.requests, "tokens": u.tokens} for u in usage_rows
        ],
        "ai_analyses": [
            {
                "kind": a.kind,
                "question": a.question,
                "result": a.result,
                "model": a.model,
                "status": a.status,
                "created_at": iso(a.created_at),
            }
            for a in analyses
        ],
    }


class DeleteAccount(BaseModel):
    confirm: str = Field(max_length=16)
    password: str | None = Field(default=None, max_length=128)


@router.delete("/")
async def delete_account(
    body: DeleteAccount,
    response: Response,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
    settings: Settings = Depends(settings_dep),
):
    """Exclusão definitiva: confirmação explícita e, havendo senha, a senha atual.

    As análises de IA da conta são apagadas junto (pergunta e resultado), em
    vez de apenas desvinculadas. Dados públicos de perfil em cache/snapshots
    seguem a retenção própria, como descrito na Política de Privacidade.
    """
    enforce(f"delete-account:{user.id}", 5)
    if body.confirm != "EXCLUIR":
        raise AppError("CONFIRMATION_REQUIRED", "Digite EXCLUIR para confirmar a exclusão da conta.", 422)
    if user.password_hash and not verify_password(body.password or "", user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "A senha atual está incorreta.", 401)
    await session.execute(delete(AIAnalysis).where(AIAnalysis.user_id == user.id))
    await session.execute(delete(User).where(User.id == user.id))
    await session.commit()
    clear_cookie(response, settings, SESSION_COOKIE)
    return {"deleted": True}
