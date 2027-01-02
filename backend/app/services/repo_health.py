"""Análise aprofundada de um repositório: sinais estruturais, nota de saúde e stack.

A nota mede sinais verificáveis (documentação, manutenção, engenharia, apresentação),
não a qualidade do código em si. Todas as funções de cálculo são puras.
"""

import base64
import re
import tomllib
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.logging import get_logger
from app.models import RepoLanguage, Repository
from app.services.github_client import GitHubClient
from app.services.sync_service import ensure_profile, normalize_login

log = get_logger(__name__)

ANALYSIS_VERSION = 1
README_MAX_CHARS = 6000

JS_MAP = {
    "react": "React",
    "vue": "Vue",
    "svelte": "Svelte",
    "next": "Next.js",
    "vite": "Vite",
    "express": "Express",
    "fastify": "Fastify",
    "@nestjs/core": "NestJS",
    "recharts": "Recharts",
    "tailwindcss": "Tailwind CSS",
    "typescript": "TypeScript",
    "prisma": "Prisma",
    "vitest": "Vitest",
    "jest": "Jest",
    "eslint": "ESLint",
    "react-router-dom": "React Router",
    "axios": "Axios",
}
PY_MAP = {
    "fastapi": "FastAPI",
    "django": "Django",
    "flask": "Flask",
    "sqlalchemy": "SQLAlchemy",
    "pydantic": "Pydantic",
    "pytest": "pytest",
    "alembic": "Alembic",
    "pandas": "pandas",
    "numpy": "NumPy",
    "uvicorn": "Uvicorn",
    "celery": "Celery",
    "httpx": "httpx",
    "requests": "requests",
    "streamlit": "Streamlit",
    "scikit-learn": "scikit-learn",
    "ruff": "Ruff",
    "black": "Black",
}
MANIFESTS = ("package.json", "requirements.txt", "pyproject.toml")


def _dep_name(spec: str) -> str:
    return re.split(r"[\s<>=!~;\[(@]", spec.strip(), maxsplit=1)[0].lower().replace("_", "-")


def parse_manifests(files: dict[str, str]) -> dict[str, list[str]]:
    """Extrai nomes de dependências por ecossistema."""
    deps: dict[str, list[str]] = {"js": [], "py": []}
    if "package.json" in files:
        try:
            import json

            data = json.loads(files["package.json"])
            deps["js"] = sorted({*(data.get("dependencies") or {}), *(data.get("devDependencies") or {})})
        except ValueError:
            pass
    py: set[str] = set()
    for line in files.get("requirements.txt", "").splitlines():
        line = line.split("#")[0].strip()
        if line and not line.startswith("-"):
            py.add(_dep_name(line))
    if "pyproject.toml" in files:
        try:
            data = tomllib.loads(files["pyproject.toml"])
            for spec in (data.get("project") or {}).get("dependencies", []):
                py.add(_dep_name(spec))
            for group in ((data.get("project") or {}).get("optional-dependencies") or {}).values():
                py.update(_dep_name(s) for s in group)
            py.update(
                k.lower()
                for k in ((data.get("tool") or {}).get("poetry") or {}).get("dependencies", {})
                if k != "python"
            )
        except tomllib.TOMLDecodeError:
            pass
    deps["py"] = sorted(py)
    return deps


def detect_stack(files: dict[str, str], paths: list[str], languages: dict[str, int]) -> dict:
    deps = parse_manifests(files)
    frameworks = [JS_MAP[d] for d in deps["js"] if d in JS_MAP] + [PY_MAP[d] for d in deps["py"] if d in PY_MAP]
    lower = [p.lower() for p in paths]
    tools = []
    if any(p == "dockerfile" or p.endswith("/dockerfile") for p in lower):
        tools.append("Docker")
    if any(p.startswith(".github/workflows/") for p in lower):
        tools.append("GitHub Actions")
    if "vercel.json" in lower:
        tools.append("Vercel")
    if any(p.endswith("schema.prisma") for p in lower):
        tools.append("Prisma")
    total = sum(languages.values()) or 1
    langs = [
        {"name": k, "bytes": v, "percent": round(v / total * 100)}
        for k, v in sorted(languages.items(), key=lambda kv: -kv[1])[:6]
    ]
    return {
        "languages": langs,
        "frameworks": sorted(set(frameworks)),
        "tools": tools,
        "manifests": sorted(files),
        "dependency_count": len(deps["js"]) + len(deps["py"]),
    }


def extract_signals(
    meta: dict, paths: list[str], readme: str | None, commits_90d: int | None, now: datetime | None = None
) -> dict:
    now = now or datetime.now(UTC)
    lower = [p.lower() for p in paths]
    root = [p for p in lower if "/" not in p]
    pushed = meta.get("pushed_at")
    pushed_days = None
    if pushed:
        pushed_days = (now - datetime.fromisoformat(pushed.replace("Z", "+00:00"))).days
    text = readme or ""
    has = lambda pred: any(pred(p) for p in lower)  # noqa: E731
    return {
        "has_readme": any(re.match(r"^readme(\.|$)", p) for p in root) or readme is not None,
        "readme_chars": len(text),
        "readme_install": bool(
            re.search(
                r"(?im)^#+\s.*(instal|getting started|como executar|execu[cç]|setup|usage|uso\b|quick ?start)", text
            )
        ),
        "readme_images": bool(re.search(r"!\[[^\]]*\]\(|<img\b", text)),
        "readme_headings": len(re.findall(r"(?m)^#{1,4}\s", text)),
        "has_description": bool(meta.get("description")),
        "topics": len(meta.get("topics") or []),
        "has_license": bool((meta.get("license") or {}).get("spdx_id") not in (None, "NOASSERTION")),
        "has_homepage": bool(meta.get("homepage")),
        "archived": bool(meta.get("archived")),
        "pushed_days": pushed_days,
        "open_issues": meta.get("open_issues_count", 0),
        "commits_90d": commits_90d,
        "has_tests": has(
            lambda p: bool(
                re.search(
                    r"(^|/)(tests?|__tests__|spec)/|(^|/)test_[^/]*\.py$|\.(test|spec)\.[jt]sx?$|_test\.(go|py)$", p
                )
            )
        ),
        "has_ci": has(lambda p: p.startswith(".github/workflows/") or p in (".gitlab-ci.yml", ".travis.yml"))
        or has(lambda p: p.startswith(".circleci/")),
        "has_lockfile": any(
            p in root
            for p in (
                "package-lock.json",
                "yarn.lock",
                "pnpm-lock.yaml",
                "poetry.lock",
                "pipfile.lock",
                "uv.lock",
                "cargo.lock",
                "go.sum",
            )
        ),
        "has_lint": has(
            lambda p: bool(
                re.search(
                    r"(^|/)(\.eslintrc[^/]*|eslint\.config\.[a-z]+|\.prettierrc[^/]*|ruff\.toml|\.flake8|\.pre-commit-config\.yaml|\.editorconfig)$",
                    p,
                )
            )
        ),
        "has_gitignore": ".gitignore" in root,
        "has_container": has(lambda p: p.endswith("dockerfile") or "docker-compose" in p),
    }


def score_repo(s: dict) -> dict:
    """Rubrica de 100 pontos em quatro categorias, com evidência por critério."""

    def crit(id_, label, ok_pts, max_pts, evidence, tip=None):
        return {
            "id": id_,
            "label": label,
            "points": ok_pts,
            "max": max_pts,
            "evidence": evidence,
            "tip": None if ok_pts >= max_pts else tip,
        }

    pushed = s["pushed_days"]
    recent_pts = 12 if pushed is not None and pushed <= 90 else 6 if pushed is not None and pushed <= 365 else 0
    issues = s["open_issues"]
    issue_pts = 4 if issues <= 10 else 2 if issues <= 30 else 0
    c90 = s["commits_90d"]
    cats = {
        "Documentação": [
            crit(
                "readme",
                "README presente",
                8 if s["has_readme"] else 0,
                8,
                "README encontrado." if s["has_readme"] else "Sem README.",
                "Crie um README explicando o que o projeto faz e como rodar.",
            ),
            crit(
                "readme_size",
                "README substancial",
                6 if s["readme_chars"] >= 1500 else 3 if s["readme_chars"] >= 500 else 0,
                6,
                f"{s['readme_chars']} caracteres.",
                "Detalhe funcionalidades, stack e arquitetura (1.500+ caracteres).",
            ),
            crit(
                "readme_install",
                "Instruções de instalação ou uso",
                6 if s["readme_install"] else 0,
                6,
                "Seção encontrada." if s["readme_install"] else "Nenhum título de instalação/uso.",
                "Adicione uma seção de instalação e execução.",
            ),
            crit(
                "description",
                "Descrição do repositório",
                4 if s["has_description"] else 0,
                4,
                "Definida." if s["has_description"] else "Vazia.",
                "Escreva uma descrição de uma linha.",
            ),
            crit(
                "topics",
                "Tópicos",
                3 if s["topics"] >= 3 else s["topics"],
                3,
                f"{s['topics']} tópico(s).",
                "Adicione ao menos 3 tópicos.",
            ),
            crit(
                "license",
                "Licença",
                3 if s["has_license"] else 0,
                3,
                "Licença detectada." if s["has_license"] else "Sem licença.",
                "Inclua um arquivo LICENSE (ex.: MIT).",
            ),
        ],
        "Manutenção": [
            crit(
                "recent",
                "Atualização recente",
                recent_pts,
                12,
                "Sem data de push." if pushed is None else f"Último push há {pushed} dias.",
                "Retome o projeto ou arquive-o explicitamente.",
            ),
            crit(
                "not_archived",
                "Não arquivado",
                0 if s["archived"] else 5,
                5,
                "Arquivado." if s["archived"] else "Ativo.",
                None,
            ),
            crit(
                "issues",
                "Issues abertas sob controle",
                issue_pts,
                4,
                f"{issues} issue(s) aberta(s).",
                "Triagem as issues antigas.",
            ),
            crit(
                "commits",
                "Commits nos últimos 90 dias",
                0 if not c90 else 4 if c90 >= 5 else 2,
                4,
                "Indisponível." if c90 is None else f"{c90} commit(s) recentes (até 30 consultados).",
                "Mantenha commits regulares.",
            ),
        ],
        "Engenharia": [
            crit(
                "tests",
                "Testes automatizados",
                10 if s["has_tests"] else 0,
                10,
                "Arquivos de teste encontrados." if s["has_tests"] else "Nenhum teste encontrado.",
                "Adicione testes para a lógica central.",
            ),
            crit(
                "ci",
                "Integração contínua",
                8 if s["has_ci"] else 0,
                8,
                "Workflow encontrado." if s["has_ci"] else "Sem CI.",
                "Configure GitHub Actions para lint e testes.",
            ),
            crit(
                "lockfile",
                "Dependências travadas",
                4 if s["has_lockfile"] else 0,
                4,
                "Lockfile presente." if s["has_lockfile"] else "Sem lockfile.",
                "Versione o lockfile.",
            ),
            crit(
                "lint",
                "Lint ou formatação",
                4 if s["has_lint"] else 0,
                4,
                "Configuração encontrada." if s["has_lint"] else "Sem configuração.",
                "Adicione ESLint/Prettier ou Ruff.",
            ),
            crit(
                "gitignore",
                ".gitignore",
                2 if s["has_gitignore"] else 0,
                2,
                "Presente." if s["has_gitignore"] else "Ausente.",
                "Adicione um .gitignore.",
            ),
            crit(
                "container",
                "Container (opcional)",
                2 if s["has_container"] else 0,
                2,
                "Dockerfile/compose encontrado." if s["has_container"] else "Não encontrado.",
                None,
            ),
        ],
        "Apresentação": [
            crit(
                "homepage",
                "Demo ou site publicado",
                6 if s["has_homepage"] else 0,
                6,
                "Homepage definida." if s["has_homepage"] else "Sem homepage.",
                "Publique uma demo e linke no repositório.",
            ),
            crit(
                "images",
                "Imagens no README",
                6 if s["readme_images"] else 0,
                6,
                "Há imagens." if s["readme_images"] else "Sem imagens.",
                "Inclua screenshots.",
            ),
            crit(
                "structure",
                "README bem estruturado",
                3 if s["readme_headings"] >= 4 else 0,
                3,
                f"{s['readme_headings']} títulos.",
                "Organize o README em seções.",
            ),
        ],
    }
    categories = []
    total = 0
    for name, items in cats.items():
        pts = sum(i["points"] for i in items)
        total += pts
        categories.append({"name": name, "points": pts, "max": sum(i["max"] for i in items), "criteria": items})
    tips = [i["tip"] for c in categories for i in c["criteria"] if i["tip"]]
    ranked = sorted(
        (i for c in categories for i in c["criteria"] if i["tip"]), key=lambda i: i["max"] - i["points"], reverse=True
    )
    return {
        "score": total,
        "max": 100,
        "categories": categories,
        "suggestions": [i["tip"] for i in ranked[:5]] or tips[:5],
    }


# ---- coleta -----------------------------------------------------------------------------


async def _optional(coro):
    try:
        return (await coro).data
    except AppError as exc:
        if exc.code in ("NOT_FOUND", "GITHUB_UNAVAILABLE"):
            return None
        raise


async def analyze_repo(
    session: AsyncSession, gh: GitHubClient, settings: Settings, owner: str, name: str, force: bool = False
) -> tuple[Repository, dict, bool]:
    owner_l = normalize_login(owner)
    result = await ensure_profile(session, gh, settings, owner_l)
    repo = (
        await session.execute(
            select(Repository).where(
                Repository.profile_id == result.profile.id,
                Repository.name.ilike(name.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_"), escape="\\"),
            )
        )
    ).scalar_one_or_none()
    if repo is None:
        raise AppError("NOT_FOUND", "Repositório não encontrado entre os públicos deste perfil.", 404)

    fresh = (
        repo.details
        and repo.details.get("version") == ANALYSIS_VERSION
        and repo.details_pushed_at == repo.pushed_at
        and repo.details_synced_at
        and (datetime.now(UTC) - repo.details_synced_at).total_seconds() < settings.ttl_repo_details
    )
    if fresh and not force:
        return repo, repo.details, result.stale

    ttl = settings.ttl_repo_details
    base = f"/repos/{result.profile.display_login}/{repo.name}"
    meta_f = await gh.get(base, ttl=ttl, what="Repositório")
    meta = meta_f.data
    branch = meta.get("default_branch") or repo.default_branch or "main"
    tree = await _optional(gh.get(f"{base}/git/trees/{branch}", {"recursive": "1"}, ttl=ttl))
    paths = [t["path"] for t in (tree or {}).get("tree", []) if t.get("type") == "blob"]
    readme_json = await _optional(gh.get(f"{base}/readme", ttl=ttl))
    readme = None
    if readme_json and readme_json.get("content"):
        readme = base64.b64decode(readme_json["content"]).decode("utf-8", errors="replace")
    languages = await _optional(gh.get(f"{base}/languages", ttl=ttl)) or {}
    since = (datetime.now(UTC) - timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
    commits = await _optional(gh.get(f"{base}/commits", {"per_page": 30, "since": since}, ttl=ttl))
    commits_90d = len(commits) if isinstance(commits, list) else None

    files: dict[str, str] = {}
    for manifest in MANIFESTS:
        if manifest in paths:
            data = await _optional(gh.get(f"{base}/contents/{manifest}", ttl=ttl))
            if data and data.get("content") and data.get("size", 0) < 200_000:
                files[manifest] = base64.b64decode(data["content"]).decode("utf-8", errors="replace")

    signals = extract_signals(meta, paths, readme, commits_90d)
    details = {
        "version": ANALYSIS_VERSION,
        "analyzed_at": datetime.now(UTC).isoformat(),
        "signals": signals,
        "health": score_repo(signals),
        "stack": detect_stack(files, paths, languages),
        "readme_excerpt": (readme or "")[:README_MAX_CHARS],
        "tree_truncated": bool((tree or {}).get("truncated")),
        "files_scanned": len(paths),
        "license": (meta.get("license") or {}).get("spdx_id"),
    }
    repo.details = details
    repo.details_synced_at = datetime.now(UTC)
    repo.details_pushed_at = repo.pushed_at
    if languages:
        rows = [{"repo_id": repo.id, "language": k, "bytes": v} for k, v in languages.items()]
        stmt = insert(RepoLanguage).values(rows)
        await session.execute(
            stmt.on_conflict_do_update(index_elements=["repo_id", "language"], set_={"bytes": stmt.excluded.bytes})
        )
    await session.commit()
    return repo, details, result.stale or meta_f.stale
