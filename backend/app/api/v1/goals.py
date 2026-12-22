"""Metas pessoais e conquistas, calculadas sobre os dados do perfil escolhido."""

from datetime import UTC, date, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_gh, require_user, settings_dep, write_limit
from app.api.v1.profiles import load_profile, repos_of
from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import get_session
from app.models import ActivityEvent, ContributionDay, GithubProfile, Goal, User
from app.services import goals as svc
from app.services.github_client import GitHubClient
from app.services.sync_service import normalize_login

router = APIRouter(prefix="/me/goals", tags=["goals"], dependencies=[Depends(write_limit)])

MAX_GOALS = 12
Login = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=39)]


class GoalIn(BaseModel):
    login: Login
    metric: str = Field(max_length=32)
    period: str | None = Field(default=None, max_length=8)
    target: int
    title: str | None = Field(default=None, max_length=80)


class GoalPatch(BaseModel):
    target: int | None = None
    title: str | None = Field(default=None, max_length=80)


async def load_data(session: AsyncSession, profile: GithubProfile, today: date) -> svc.GoalData:
    since = datetime.now(UTC) - timedelta(days=400)
    events = (
        await session.execute(
            select(ActivityEvent).where(ActivityEvent.profile_id == profile.id, ActivityEvent.created_at >= since)
        )
    ).scalars()
    event_days: dict[date, int] = {}
    commit_days: dict[date, int] = {}
    for e in events:
        d = e.created_at.date()
        event_days[d] = event_days.get(d, 0) + 1
        if e.type == "PushEvent":
            commit_days[d] = commit_days.get(d, 0) + (e.commit_count or 1)
    cal = (await session.execute(select(ContributionDay).where(ContributionDay.profile_id == profile.id))).scalars()
    cal_days = {c.day: c.count for c in cal}
    return svc.GoalData(
        today=today,
        days=cal_days or event_days,
        days_basis="contributions" if cal_days else "events",
        commit_days=commit_days,
        repos=await repos_of(session, profile.id),
    )


def goal_title(g: Goal) -> str:
    if g.title:
        return g.title
    spec = svc.METRICS[g.metric]
    suffix = {"week": " por semana", "month": " por mês", None: ""}[g.period]
    return f"{g.target} {spec['unit']}{suffix}"


def goal_out(g: Goal, login: str, data: svc.GoalData) -> dict:
    progress = svc.evaluate(g.metric, g.period, g.target, g.created_at.date(), data)
    return {
        "id": g.id,
        "login": login,
        "metric": g.metric,
        "label": svc.METRICS[g.metric]["label"],
        "unit": svc.METRICS[g.metric]["unit"],
        "period": g.period,
        "target": g.target,
        "title": goal_title(g),
        "custom_title": g.title,
        "created_at": g.created_at.isoformat(),
        "basis": data.days_basis if g.metric in ("contributions", "active_days", "streak") else None,
        "progress": progress,
    }


def catalog() -> list[dict]:
    return [
        {"metric": k, "label": v["label"], "unit": v["unit"], "periods": v["periods"], "hint": v["hint"]}
        for k, v in svc.METRICS.items()
    ]


@router.get("")
async def list_goals(
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    rows = (
        await session.execute(
            select(Goal, GithubProfile)
            .join(GithubProfile, GithubProfile.id == Goal.profile_id)
            .where(Goal.user_id == user.id)
            .order_by(Goal.created_at)
        )
    ).all()
    today = datetime.now(UTC).date()
    cache: dict[int, svc.GoalData] = {}
    stale: dict[int, bool] = {}
    out, goal_xp = [], 0
    for goal, profile in rows:
        if profile.id not in cache:
            try:  # atualiza (com cache); se o GitHub falhar, usa o que já está salvo
                res = await load_profile(session, gh, settings, profile.login)
                stale[profile.id] = res.stale
            except AppError:
                stale[profile.id] = True
            cache[profile.id] = await load_data(session, profile, today)
        item = goal_out(goal, profile.display_login, cache[profile.id])
        goal_xp += item["progress"]["xp"]
        out.append(item)

    profiles = {p.id: p for _, p in rows}
    ach: list[dict] = []
    for pid, data in cache.items():
        for a in svc.achievements(data):
            ach.append({**a, "login": profiles[pid].display_login})
    xp = goal_xp + sum(a["xp"] for a in ach if a["earned"])
    return {
        "goals": out,
        "achievements": ach,
        "summary": {
            **svc.level_info(xp),
            "goal_xp": goal_xp,
            "achievement_xp": xp - goal_xp,
            "stale": any(stale.values()),
        },
        "catalog": catalog(),
        "limit": MAX_GOALS,
    }


@router.post("", status_code=201)
async def create_goal(
    body: GoalIn,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    period = body.period or None
    error = svc.validate_goal(body.metric, period, body.target)
    if error:
        raise AppError("VALIDATION_ERROR", error, 422)
    count = (await session.execute(select(func.count()).select_from(Goal).where(Goal.user_id == user.id))).scalar_one()
    if count >= MAX_GOALS:
        raise AppError("GOAL_LIMIT", f"Você já tem {MAX_GOALS} metas. Remova alguma para criar outra.", 409)
    res = await load_profile(session, gh, settings, normalize_login(body.login))
    profile = res.profile
    dup = (
        await session.execute(
            select(Goal.id).where(
                Goal.user_id == user.id,
                Goal.profile_id == profile.id,
                Goal.metric == body.metric,
                Goal.period.is_(None) if period is None else Goal.period == period,
            )
        )
    ).first()
    if dup:
        raise AppError("GOAL_EXISTS", "Você já tem uma meta deste tipo para este perfil. Edite a existente.", 409)
    goal = Goal(
        user_id=user.id,
        profile_id=profile.id,
        metric=body.metric,
        period=period,
        target=body.target,
        title=(body.title or "").strip() or None,
    )
    session.add(goal)
    await session.commit()
    await session.refresh(goal)
    data = await load_data(session, profile, datetime.now(UTC).date())
    return {"goal": goal_out(goal, profile.display_login, data)}


async def own_goal(session: AsyncSession, user: User, goal_id: int) -> Goal:
    goal = await session.get(Goal, goal_id)
    if goal is None or goal.user_id != user.id:
        raise AppError("NOT_FOUND", "Meta não encontrada.", 404)
    return goal


@router.patch("/{goal_id}")
async def update_goal(
    goal_id: int,
    body: GoalPatch,
    user: User = Depends(require_user),
    session: AsyncSession = Depends(get_session),
):
    goal = await own_goal(session, user, goal_id)
    if body.target is not None:
        error = svc.validate_goal(goal.metric, goal.period, body.target)
        if error:
            raise AppError("VALIDATION_ERROR", error, 422)
        goal.target = body.target
    if "title" in body.model_fields_set:
        goal.title = (body.title or "").strip() or None
    await session.commit()
    profile = await session.get(GithubProfile, goal.profile_id)
    data = await load_data(session, profile, datetime.now(UTC).date())
    return {"goal": goal_out(goal, profile.display_login, data)}


@router.delete("/{goal_id}")
async def delete_goal(goal_id: int, user: User = Depends(require_user), session: AsyncSession = Depends(get_session)):
    await own_goal(session, user, goal_id)
    await session.execute(delete(Goal).where(Goal.id == goal_id))
    await session.commit()
    return {"ok": True}
