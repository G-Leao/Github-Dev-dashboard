"""Monta o contexto enviado ao modelo a partir do que já está no banco.

Princípio: o código calcula, o modelo interpreta. Campos vazios são omitidos para poupar tokens.
"""

import hashlib
import json
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from app.services import analytics

MAX_DESC = 160
MAX_REPOS_RECENT = 12
MAX_REPOS_STARS = 5


def clean(value: Any) -> Any:
    """Remove None, False, strings vazias e coleções vazias (preserva 0 e True)."""
    if isinstance(value, dict):
        out = {k: clean(v) for k, v in value.items()}
        return {k: v for k, v in out.items() if v not in (None, False, "", [], {})}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


def to_json(data: dict) -> str:
    return json.dumps(clean(data), ensure_ascii=False, separators=(",", ":"))


def normalize_question(q: str) -> str:
    return re.sub(r"\s+", " ", q.strip().lower()).rstrip(".!? ")


def data_version(profile, repos, event_count: int) -> str:
    latest = max((r.pushed_at for r in repos if r.pushed_at), default=None)
    raw = f"{profile.id}|{len(repos)}|{latest}|{sum(r.stars for r in repos)}|{profile.followers}|{event_count}"
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def repo_brief(r, full: bool = False) -> dict:
    d = {
        "nome": r.name,
        "descricao": (r.description or "")[:MAX_DESC],
        "linguagem": r.language,
        "topicos": list(r.topics or [])[:8],
        "estrelas": r.stars,
        "forks": r.forks,
        "issues_abertas": r.open_issues,
        "criado_em": r.created_at_gh.date().isoformat() if r.created_at_gh else None,
        "ultimo_push": r.pushed_at.date().isoformat() if r.pushed_at else None,
        "e_fork": r.is_fork,
        "arquivado": r.is_archived,
        "tem_homepage": bool(r.homepage),
    }
    if full:
        d["tamanho_kb"] = r.size_kb
    return d


def select_repos(repos: list, question: str) -> list:
    own = sorted(repos, key=lambda r: r.pushed_at or datetime.min.replace(tzinfo=UTC), reverse=True)
    chosen: dict[int, Any] = {r.id: r for r in own[:MAX_REPOS_RECENT]}
    for r in sorted(repos, key=lambda r: r.stars, reverse=True)[:MAX_REPOS_STARS]:
        chosen.setdefault(r.id, r)
    q = question.lower()
    for r in repos:
        if len(r.name) >= 3 and r.name.lower() in q:
            chosen.setdefault(r.id, r)
    return list(chosen.values())


def profile_context(profile, repos, events, bytes_by_repo, snapshots, calendar_days, question: str = "") -> dict:
    now = datetime.now(UTC)
    own = [r for r in repos if not r.is_fork]
    langs = analytics.language_stats(repos, bytes_by_repo)
    base_days = calendar_days or {}
    if not base_days:
        for e in events:
            base_days[e.created_at.date()] = base_days.get(e.created_at.date(), 0) + 1
    by_type: dict[str, int] = {}
    for e in events:
        by_type[e.type] = by_type.get(e.type, 0) + 1
    evolution = None
    if len(snapshots) >= 2:
        first, last = snapshots[0], snapshots[-1]
        evolution = {
            "desde": first.snapshot_date.isoformat(),
            "ate": last.snapshot_date.isoformat(),
            "variacao_estrelas": last.total_stars - first.total_stars,
            "variacao_seguidores": last.followers - first.followers,
            "variacao_repositorios": last.public_repos - first.public_repos,
        }
    return {
        "data_atual": now.date().isoformat(),
        "perfil": {
            "login": profile.display_login,
            "nome": profile.name,
            "bio": profile.bio,
            "empresa": profile.company,
            "localizacao": profile.location,
            "conta_criada_em": profile.created_at_gh.date().isoformat() if profile.created_at_gh else None,
            "repositorios_publicos": profile.public_repos,
            "seguidores": profile.followers,
            "seguindo": profile.following,
        },
        "metricas": {
            "repositorios_carregados": len(repos),
            "repositorios_proprios_sem_forks": len(own),
            "forks_ignorados_nos_agregados": len(repos) - len(own),
            "estrelas_totais_sem_forks": sum(r.stars for r in own),
            "linguagens": {
                "base_do_calculo": langs["basis"],
                "top": [{"nome": i["name"], "percentual": i["percent"]} for i in langs["items"]],
            },
            "com_push_nos_ultimos_90_dias": sum(
                1 for r in own if r.pushed_at and now - r.pushed_at <= timedelta(days=90)
            ),
            "sem_descricao": sum(1 for r in own if not r.description),
            "sem_topicos": sum(1 for r in own if not r.topics),
            "com_homepage": sum(1 for r in own if r.homepage),
            "arquivados": sum(1 for r in own if r.is_archived),
        },
        "atividade": {
            "janela_eventos": analytics.activity_window(events),
            "eventos_por_tipo": by_type,
            "commits_por_repositorio": {c["repo"]: c["commits"] for c in analytics.commits_by_repo(events)},
            "base_de_dias_ativos": "calendario_de_contribuicoes" if calendar_days else "eventos_publicos",
            "sequencias": analytics.streaks(base_days),
            "consistencia_52_semanas": analytics.consistency(base_days),
        },
        "evolucao_no_historico_salvo": evolution,
        "repositorios": [repo_brief(r) for r in select_repos(repos, question)],
    }


def repo_context(repo, details: dict) -> dict:
    s = details["signals"]
    health = details["health"]
    return {
        "data_atual": datetime.now(UTC).date().isoformat(),
        "repositorio": repo_brief(repo, full=True) | {"licenca": details.get("license")},
        "nota_de_saude": {
            "total": health["score"],
            "maximo": 100,
            "categorias": {c["name"]: f"{c['points']}/{c['max']}" for c in health["categories"]},
            "criterios_que_perderam_pontos": [
                {"criterio": i["label"], "evidencia": i["evidence"]}
                for c in health["categories"]
                for i in c["criteria"]
                if i["points"] < i["max"]
            ],
        },
        "stack_detectada": {
            "linguagens": [{"nome": x["name"], "percentual": x["percent"]} for x in details["stack"]["languages"]],
            "frameworks": details["stack"]["frameworks"],
            "ferramentas": details["stack"]["tools"],
        },
        "sinais": {
            "tem_testes": s["has_tests"],
            "tem_ci": s["has_ci"],
            "commits_90_dias": s["commits_90d"],
            "dias_desde_o_ultimo_push": s["pushed_days"],
            "caracteres_do_readme": s["readme_chars"],
        },
        "arvore_truncada": details["tree_truncated"],
    }


# Métricas comparadas lado a lado no contexto da IA: o código calcula a
# diferença, o modelo só interpreta (Fase 3 do docs/PLANO.md).
_COMPARE_METRICS = [
    ("seguidores", ("perfil", "seguidores")),
    ("seguindo", ("perfil", "seguindo")),
    ("repositorios_publicos", ("perfil", "repositorios_publicos")),
    ("repositorios_proprios_sem_forks", ("metricas", "repositorios_proprios_sem_forks")),
    ("estrelas_totais_sem_forks", ("metricas", "estrelas_totais_sem_forks")),
    ("com_push_nos_ultimos_90_dias", ("metricas", "com_push_nos_ultimos_90_dias")),
    ("sem_descricao", ("metricas", "sem_descricao")),
    ("sem_topicos", ("metricas", "sem_topicos")),
    ("com_homepage", ("metricas", "com_homepage")),
]


def _dig(ctx: dict, path: tuple[str, str]):
    return (ctx.get(path[0]) or {}).get(path[1])


def compare_context(ctx_a: dict, ctx_b: dict) -> dict:
    """Contexto da comparação: os dois perfis + diferenças já calculadas."""
    diferencas = {}
    for label, path in _COMPARE_METRICS:
        a, b = _dig(ctx_a, path), _dig(ctx_b, path)
        if isinstance(a, (int, float)) and isinstance(b, (int, float)):
            diferencas[label] = {"lado_a": a, "lado_b": b, "diferenca_a_menos_b": a - b}

    def langs(ctx):
        return [i["nome"] for i in (_dig(ctx, ("metricas", "linguagens")) or {}).get("top", [])]

    langs_a, langs_b = langs(ctx_a), langs(ctx_b)
    return {
        "lado_a": ctx_a,
        "lado_b": ctx_b,
        "comparacao_calculada": {
            "diferencas": diferencas,
            "linguagens_em_comum": [name for name in langs_a if name in langs_b],
            "linguagens_so_lado_a": [name for name in langs_a if name not in langs_b],
            "linguagens_so_lado_b": [name for name in langs_b if name not in langs_a],
            "conta_criada_em": {
                "lado_a": _dig(ctx_a, ("perfil", "conta_criada_em")),
                "lado_b": _dig(ctx_b, ("perfil", "conta_criada_em")),
            },
        },
    }
