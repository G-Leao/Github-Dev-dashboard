from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_gh, read_limit, settings_dep
from app.api.v1.profiles import bytes_map, load_profile, repos_of
from app.api.v1.repos import analysis_out
from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import get_session
from app.services import analytics
from app.services.github_client import GitHubClient
from app.services.profile_review import review_profile
from app.services.repo_health import analyze_repo

router = APIRouter(prefix="/compare", tags=["compare"], dependencies=[Depends(read_limit)])


def split_repo(value: str) -> tuple[str, str]:
    parts = value.strip().split("/")
    if len(parts) != 2 or not all(parts):
        raise AppError("VALIDATION_ERROR", "Use o formato dono/repositório.", 422)
    return parts[0], parts[1]


@router.get("/repos")
async def compare_repos(
    a: str = Query(max_length=120),
    b: str = Query(max_length=120),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    out = []
    for value in (a, b):
        repo, details, stale = await analyze_repo(session, gh, settings, *split_repo(value))
        out.append(analysis_out(repo, details, stale))
    rows = [
        ("Nota de saúde", [x["health"]["score"] for x in out], "higher"),
        ("Estrelas", [x["repo"]["stars"] for x in out], "higher"),
        ("Forks", [x["repo"]["forks"] for x in out], "higher"),
        ("Issues abertas", [x["repo"]["open_issues"] for x in out], "lower"),
        ("Dias desde o último push", [x["signals"]["pushed_days"] for x in out], "lower"),
        ("Tamanho (KB)", [x["repo"]["size_kb"] for x in out], None),
        ("Testes", [x["signals"]["has_tests"] for x in out], None),
        ("CI", [x["signals"]["has_ci"] for x in out], None),
    ]
    return {"items": out, "rows": [{"label": lbl, "values": v, "better": d} for lbl, v, d in rows]}


@router.get("/profiles")
async def compare_profiles(
    a: str = Query(max_length=40),
    b: str = Query(max_length=40),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    sides = []
    for login in (a, b):
        result = await load_profile(session, gh, settings, login)
        p = result.profile
        repos = await repos_of(session, p.id)
        own = [r for r in repos if not r.is_fork]
        langs = analytics.language_stats(repos, await bytes_map(session, [r.id for r in repos]))
        sides.append(
            {
                "login": p.display_login,
                "followers": p.followers,
                "public_repos": p.public_repos,
                "own_repos": len(own),
                "stars": sum(r.stars for r in own),
                "languages": [i["name"] for i in langs["items"][:3]],
                "review_score": review_profile(p, repos, None)["score"],
            }
        )
    rows = [
        ("Seguidores", "followers", "higher"),
        ("Repositórios públicos", "public_repos", "higher"),
        ("Repositórios próprios", "own_repos", "higher"),
        ("Estrelas (sem forks)", "stars", "higher"),
        ("Nota de apresentação do perfil", "review_score", "higher"),
    ]
    return {
        "items": sides,
        "rows": [{"label": lbl, "values": [s[k] for s in sides], "better": d} for lbl, k, d in rows],
        "languages": [s["languages"] for s in sides],
    }
