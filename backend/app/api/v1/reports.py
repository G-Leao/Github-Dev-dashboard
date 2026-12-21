from typing import Literal

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_gh, read_limit, settings_dep
from app.api.v1.profiles import load_profile, meta, repos_of
from app.core.config import Settings
from app.db.session import get_session
from app.services.ai_service import load_inputs
from app.services.github_client import GitHubClient
from app.services.report_service import build_report

router = APIRouter(prefix="/profiles", tags=["reports"], dependencies=[Depends(read_limit)])


async def _report(session, gh, settings, login, period):
    result = await load_profile(session, gh, settings, login)
    repos = await repos_of(session, result.profile.id)
    events, cal, snaps = await load_inputs(session, result.profile, settings)
    return result, build_report(result.profile, repos, events, snaps, dict(cal), period)


@router.get("/{login}/report")
async def report(
    login: str,
    period: Literal["month", "quarter"] = "month",
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    result, data = await _report(session, gh, settings, login, period)
    return {**data, "meta": meta(result, gh)}


@router.get("/{login}/report.md", response_class=PlainTextResponse)
async def report_markdown(
    login: str,
    period: Literal["month", "quarter"] = "month",
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    _, data = await _report(session, gh, settings, login, period)
    return PlainTextResponse(
        data["markdown"], headers={"Content-Disposition": f'attachment; filename="relatorio-{login}-{period}.md"'}
    )
