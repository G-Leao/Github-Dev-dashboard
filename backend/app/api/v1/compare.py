"""Comparação lado a lado (Fase 2 do docs/PLANO.md).

Os dois lados são carregados em paralelo, cada um com a própria sessão
(AsyncSession não é segura para uso concorrente). Um lado que falha — ex.:
usuário inexistente — não apaga o outro: a resposta traz `items` com `None`
na posição que falhou e `errors` na mesma posição, com código e mensagem.
Erros de formato (login inválido, mesmo perfil dos dois lados, repositório
sem o formato dono/nome) continuam sendo 422 da requisição inteira, porque
são problema do pedido, não de um lado.
"""

import asyncio
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import get_gh, read_limit, settings_dep
from app.api.serializers import iso
from app.api.v1.profiles import bytes_map, load_profile, repos_of
from app.api.v1.repos import analysis_out
from app.core.config import Settings
from app.core.errors import AppError
from app.db.session import get_session
from app.services import analytics
from app.services.compare_summary import summarize
from app.services.github_client import GitHubClient
from app.services.profile_review import review_profile
from app.services.repo_health import analyze_repo
from app.services.sync_service import normalize_login

router = APIRouter(prefix="/compare", tags=["compare"], dependencies=[Depends(read_limit)])


def clean_login(value: str) -> str:
    """Aceita login puro, @login ou URL do GitHub colada; devolve o login validado."""
    text = (value or "").strip()
    for prefix in ("https://github.com/", "http://github.com/", "https://www.github.com/", "github.com/"):
        if text.lower().startswith(prefix):
            text = text[len(prefix) :]
            break
    text = text.split("/")[0].split("?")[0].split("#")[0].lstrip("@")
    return normalize_login(text)


def split_repo(value: str) -> tuple[str, str]:
    text = (value or "").strip()
    for prefix in ("https://github.com/", "http://github.com/", "https://www.github.com/", "github.com/"):
        if text.lower().startswith(prefix):
            text = text[len(prefix) :]
            break
    parts = [p for p in text.split("?")[0].split("#")[0].split("/") if p]
    if len(parts) < 2:
        raise AppError("VALIDATION_ERROR", "Use o formato dono/repositório.", 422)
    owner, name = parts[0].lstrip("@"), parts[1].removesuffix(".git")
    if not name:
        raise AppError("VALIDATION_ERROR", "Use o formato dono/repositório.", 422)
    return normalize_login(owner), name


def _side_error(value: str, exc: AppError) -> dict:
    return {"input": value, "code": exc.code, "message": exc.message, "status": exc.status}


def _maker(session: AsyncSession) -> async_sessionmaker[AsyncSession]:
    # Sessões irmãs no mesmo engine da sessão injetada: cada lado usa a sua,
    # então o carregamento em paralelo não compartilha estado transacional.
    return async_sessionmaker(session.bind, expire_on_commit=False)


async def _profile_side(maker, gh: GitHubClient, settings: Settings, login: str) -> dict:
    async with maker() as session:
        try:
            result = await load_profile(session, gh, settings, login)
            p = result.profile
            repos = await repos_of(session, p.id)
            own = [r for r in repos if not r.is_fork]
            langs = analytics.language_stats(repos, await bytes_map(session, [r.id for r in repos]), top=5)
            age_days = (datetime.now(UTC) - p.created_at_gh).days if p.created_at_gh else None
            return {
                "login": p.display_login,
                "name": p.name,
                "bio": p.bio,
                "avatar_url": p.avatar_url,
                "html_url": p.html_url or f"https://github.com/{p.display_login}",
                "followers": p.followers,
                "following": p.following,
                "public_repos": p.public_repos,
                "own_repos": len(own),
                "stars": sum(r.stars for r in own),
                "forks": sum(r.forks for r in own),
                "created_at": iso(p.created_at_gh),
                "account_age_days": age_days,
                "languages": [
                    {"name": i["name"], "percent": i["percent"], "value": i["value"]} for i in langs["items"]
                ],
                "languages_basis": langs["basis"],
                "top_repos": [
                    {
                        "name": r.name,
                        "full_name": r.full_name,
                        "description": r.description,
                        "language": r.language,
                        "stars": r.stars,
                        "forks": r.forks,
                        "html_url": r.html_url or f"https://github.com/{r.full_name}",
                    }
                    for r in analytics.top_repos(own, n=3)
                ],
                "review_score": review_profile(p, repos, None)["score"],
                "stale": result.stale,
            }
        except AppError:
            await session.rollback()
            raise


@router.get("/profiles")
async def compare_profiles(
    a: str = Query(max_length=200),
    b: str = Query(max_length=200),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    logins = [clean_login(a), clean_login(b)]
    if logins[0] == logins[1]:
        raise AppError("VALIDATION_ERROR", "Informe dois perfis diferentes para comparar.", 422)
    maker = _maker(session)
    results = await asyncio.gather(
        *(_profile_side(maker, gh, settings, login) for login in logins),
        return_exceptions=True,
    )
    items: list[dict | None] = []
    errors: list[dict | None] = []
    for login, result in zip(logins, results, strict=True):
        if isinstance(result, AppError):
            items.append(None)
            errors.append(_side_error(login, result))
        elif isinstance(result, BaseException):
            raise result
        else:
            items.append(result)
            errors.append(None)
    rows = [
        ("Seguidores", "followers", "higher"),
        ("Seguindo", "following", None),
        ("Repositórios públicos", "public_repos", "higher"),
        ("Repositórios próprios", "own_repos", "higher"),
        ("Estrelas (sem forks)", "stars", "higher"),
        ("Forks recebidos (sem forks)", "forks", "higher"),
        ("Idade da conta (dias)", "account_age_days", None),
        ("Nota de apresentação do perfil", "review_score", "higher"),
    ]
    out_rows = [{"label": lbl, "values": [s[k] if s else None for s in items], "better": d} for lbl, k, d in rows]
    summary = None
    if all(items):
        summary = summarize(
            [f"@{s['login']}" for s in items],
            out_rows,
            languages=[s["languages"] for s in items],
            account_age_days=[s["account_age_days"] for s in items],
        )
    return {
        "items": items,
        "errors": errors,
        "rows": out_rows,
        "languages": [s["languages"] if s else [] for s in items],
        # Fallback honesto sem IA (Fase 3): resumo determinístico dos números.
        "summary": summary,
    }


async def _repo_side(maker, gh: GitHubClient, settings: Settings, owner: str, name: str) -> dict:
    async with maker() as session:
        try:
            repo, details, stale = await analyze_repo(session, gh, settings, owner, name)
            return analysis_out(repo, details, stale)
        except AppError:
            await session.rollback()
            raise


@router.get("/repos")
async def compare_repos(
    a: str = Query(max_length=200),
    b: str = Query(max_length=200),
    session: AsyncSession = Depends(get_session),
    gh: GitHubClient = Depends(get_gh),
    settings: Settings = Depends(settings_dep),
):
    targets = [split_repo(a), split_repo(b)]
    if (targets[0][0], targets[0][1].lower()) == (targets[1][0], targets[1][1].lower()):
        raise AppError("VALIDATION_ERROR", "Informe dois repositórios diferentes para comparar.", 422)
    maker = _maker(session)
    results = await asyncio.gather(
        *(_repo_side(maker, gh, settings, owner, name) for owner, name in targets),
        return_exceptions=True,
    )
    items: list[dict | None] = []
    errors: list[dict | None] = []
    for (owner, name), result in zip(targets, results, strict=True):
        if isinstance(result, AppError):
            items.append(None)
            errors.append(_side_error(f"{owner}/{name}", result))
        elif isinstance(result, BaseException):
            raise result
        else:
            items.append(result)
            errors.append(None)

    def values(fn):
        return [fn(x) if x else None for x in items]

    rows = [
        ("Nota de saúde", values(lambda x: x["health"]["score"]), "higher"),
        ("Estrelas", values(lambda x: x["repo"]["stars"]), "higher"),
        ("Forks", values(lambda x: x["repo"]["forks"]), "higher"),
        ("Issues abertas", values(lambda x: x["repo"]["open_issues"]), "lower"),
        ("Dias desde o último push", values(lambda x: x["signals"]["pushed_days"]), "lower"),
        ("Tamanho (KB)", values(lambda x: x["repo"]["size_kb"]), None),
        ("Testes", values(lambda x: x["signals"]["has_tests"]), None),
        ("CI", values(lambda x: x["signals"]["has_ci"]), None),
    ]
    out_rows = [{"label": lbl, "values": v, "better": d} for lbl, v, d in rows]
    summary = summarize([x["repo"]["full_name"] for x in items], out_rows) if all(items) else None
    return {"items": items, "errors": errors, "rows": out_rows, "summary": summary}
