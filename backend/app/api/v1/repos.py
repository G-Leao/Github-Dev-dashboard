from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import current_user, get_gh, read_limit, settings_dep
from app.api.serializers import iso, repo_out
from app.api.v1.profiles import load_profile, meta, repos_of
from app.core.config import Settings
from app.db.session import get_session
from app.models import User
from app.services.github_client import GitHubClient
from app.services.repo_health import analyze_repo

router = APIRouter(tags=["repos"], dependencies=[Depends(read_limit)])


def analysis_out(repo, details: dict, stale: bool) -> dict:
    return {
        "repo": repo_out(repo),
        "health": details["health"],
        "stack": details["stack"],
        "signals": details["signals"],
        "license": details.get("license"),
        "analyzed_at": details["analyzed_at"],
        "tree_truncated": details["tree_truncated"],
        "files_scanned": details["files_scanned"],
        "stale": stale,
        "disclaimer": "A nota mede sinais estruturais do repositório, não a qualidade do código.",
    }


@router.get("/repos/{owner}/{name}/analysis")
async def repo_analysis(
    owner: str,
    name: str,
    force: bool = False,
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
    user: User | None = Depends(current_user),
):
    repo, details, stale = await analyze_repo(session, gh, settings, owner, name, force=force and user is not None)
    return analysis_out(repo, details, stale)


@router.get("/profiles/{login}/stack")
async def profile_stack(
    login: str,
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    """Stack agregada: linguagens, tópicos e o que já foi detectado nos repositórios analisados."""
    result = await load_profile(session, gh, settings, login)
    repos = [r for r in await repos_of(session, result.profile.id) if not r.is_fork]
    topics: dict[str, int] = {}
    for r in repos:
        for t in r.topics or []:
            topics[t] = topics.get(t, 0) + 1
    frameworks: dict[str, int] = {}
    tools: dict[str, int] = {}
    analyzed = 0
    for r in repos:
        if r.details:
            analyzed += 1
            for f in r.details["stack"]["frameworks"]:
                frameworks[f] = frameworks.get(f, 0) + 1
            for t in r.details["stack"]["tools"]:
                tools[t] = tools.get(t, 0) + 1
    rank = lambda d: [{"name": k, "repos": v} for k, v in sorted(d.items(), key=lambda kv: (-kv[1], kv[0]))]  # noqa: E731
    return {
        "topics": rank(topics)[:12],
        "frameworks": rank(frameworks),
        "tools": rank(tools),
        "analyzed_repos": analyzed,
        "total_repos": len(repos),
        "note": "Frameworks e ferramentas vêm dos repositórios já analisados em detalhe.",
        "meta": meta(result, gh),
    }


__all__ = ["router", "iso", "select"]
