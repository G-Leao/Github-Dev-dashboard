"""Revisão de perfil com visão de recrutador: checklist determinístico e nota."""

from datetime import UTC, datetime, timedelta
from typing import Any


def _pct(part: int, total: int) -> float:
    return round(part / total * 100) if total else 0


def review_profile(profile: Any, repos: list[Any], pinned_names: list[str] | None) -> dict:
    own = [r for r in repos if not r.is_fork]
    now = datetime.now(UTC)
    recent = [r for r in own if r.pushed_at and now - r.pushed_at <= timedelta(days=90)]
    with_desc = [r for r in own if r.description]
    with_topics = [r for r in own if r.topics]
    with_home = [r for r in own if r.homepage]
    has_profile_readme = any(r.name.lower() == profile.login for r in repos)

    checks: list[dict] = []

    def add(id_, label, points, max_points, evidence, tip=None):
        checks.append(
            {
                "id": id_,
                "label": label,
                "points": round(points, 1),
                "max": max_points,
                "ok": points >= max_points * 0.999,
                "evidence": evidence,
                "tip": tip,
            }
        )

    add(
        "bio",
        "Biografia preenchida",
        10 if profile.bio else 0,
        10,
        "Biografia presente." if profile.bio else "Sem biografia.",
        None if profile.bio else "Escreva 1 ou 2 linhas dizendo o que você faz e com o quê.",
    )
    add(
        "links",
        "Site, empresa ou localização informados",
        min(10, 4 * sum(bool(x) for x in (profile.blog, profile.company, profile.location))),
        10,
        f"{sum(bool(x) for x in (profile.blog, profile.company, profile.location))} de 3 campos preenchidos.",
        "Adicione um link de portfólio ou LinkedIn no campo de site.",
    )
    add(
        "profile_readme",
        "README de perfil (repositório com o seu nome)",
        10 if has_profile_readme else 0,
        10,
        "Repositório de perfil encontrado." if has_profile_readme else "Não há repositório com o seu login.",
        None
        if has_profile_readme
        else f"Crie o repositório {profile.display_login}/{profile.display_login} com um README.",
    )
    if pinned_names is None:
        add("pinned", "Repositórios fixados", 0, 0, "Não verificável sem GITHUB_TOKEN no servidor.")
    else:
        add(
            "pinned",
            "Repositórios fixados",
            min(10, len(pinned_names) / 6 * 10),
            10,
            f"{len(pinned_names)} de 6 fixados.",
            "Fixe os seus 4 a 6 melhores projetos.",
        )
    add(
        "descriptions",
        "Repositórios com descrição",
        15 * len(with_desc) / len(own) if own else 0,
        15,
        f"{len(with_desc)} de {len(own)} repositórios próprios ({_pct(len(with_desc), len(own))}%).",
        "Dê uma descrição curta a cada repositório.",
    )
    add(
        "topics",
        "Repositórios com tópicos",
        10 * len(with_topics) / len(own) if own else 0,
        10,
        f"{len(with_topics)} de {len(own)} com tópicos.",
        "Use tópicos (ex.: react, fastapi) para facilitar a busca.",
    )
    add(
        "demos",
        "Projetos com demo ou site",
        10 * min(1, len(with_home) / 3),
        10,
        f"{len(with_home)} repositório(s) com homepage.",
        "Publique ao menos 3 projetos e linke o endereço.",
    )
    add(
        "activity",
        "Atividade nos últimos 90 dias",
        15 * min(1, len(recent) / 3),
        15,
        f"{len(recent)} repositório(s) próprio(s) com push recente.",
        "Mantenha vivo ao menos um projeto por mês.",
    )
    add(
        "volume",
        "Volume de projetos próprios",
        10 * min(1, len(own) / 5),
        10,
        f"{len(own)} repositório(s) próprio(s) (sem forks).",
        "Tenha ao menos 5 projetos próprios públicos.",
    )

    total_max = sum(c["max"] for c in checks) or 1
    score = round(sum(c["points"] for c in checks) / total_max * 100)
    tips = [
        c["tip"] for c in sorted(checks, key=lambda c: c["max"] - c["points"], reverse=True) if c["tip"] and not c["ok"]
    ][:5]
    return {
        "score": score,
        "checks": checks,
        "suggestions": tips,
        "note": "A nota mede sinais públicos de apresentação, não a qualidade do código.",
    }
