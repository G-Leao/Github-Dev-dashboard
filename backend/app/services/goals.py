"""Metas, XP e conquistas. Funções puras: recebem os dados já carregados e devolvem números.

Nada aqui é gravado como "progresso": tudo é recalculado a partir das atividades e repositórios
salvos. Assim o resultado é sempre explicável e reproduzível. O histórico de uma meta periódica
conta apenas os períodos a partir da criação dela.
"""

import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any

from app.services import analytics

# metric -> rótulo, unidade, períodos aceitos (None = total, sem período)
METRICS: dict[str, dict] = {
    "commits": {
        "label": "Commits",
        "unit": "commits",
        "periods": ["week", "month"],
        "hint": "Commits enviados (eventos públicos recentes do GitHub).",
    },
    "contributions": {
        "label": "Contribuições",
        "unit": "contribuições",
        "periods": ["week", "month"],
        "hint": "Calendário do GitHub (commits, PRs, issues e revisões) quando há token; senão, eventos públicos.",
    },
    "active_days": {
        "label": "Dias ativos",
        "unit": "dias",
        "periods": ["week", "month"],
        "hint": "Dias com ao menos uma contribuição.",
    },
    "streak": {
        "label": "Sequência de dias",
        "unit": "dias seguidos",
        "periods": [None],
        "hint": "Dias consecutivos com atividade, contando até hoje ou ontem.",
    },
    "stars": {
        "label": "Estrelas",
        "unit": "estrelas",
        "periods": [None],
        "hint": "Soma das estrelas dos repositórios próprios (sem forks nem arquivados).",
    },
    "repos": {
        "label": "Repositórios",
        "unit": "repositórios",
        "periods": [None],
        "hint": "Repositórios próprios, sem forks nem arquivados.",
    },
    "healthy_repos": {
        "label": "Repositórios bem documentados",
        "unit": "repositórios",
        "periods": [None],
        "hint": "Repositórios com nota de saúde 70 ou mais. Só conta os que você já analisou na aba Repositórios.",
    },
}

PERIOD_XP = {"week": 40, "month": 120}
TOTAL_GOAL_XP = 150
ACHIEVEMENT_XP = 50
HEALTHY_SCORE = 70
HISTORY_PERIODS = {"week": 12, "month": 6}
MAX_TARGET = 100_000


@dataclass
class GoalData:
    """Dados de um perfil, já carregados do banco."""

    today: date
    days: dict[date, int] = field(default_factory=dict)  # série de contribuições por dia
    days_basis: str = "events"  # "contributions" ou "events"
    commit_days: dict[date, int] = field(default_factory=dict)  # commits (PushEvent) por dia
    repos: list[Any] = field(default_factory=list)


def validate_goal(metric: str, period: str | None, target: int) -> str | None:
    """Devolve a mensagem de erro, ou None se a combinação for válida."""
    spec = METRICS.get(metric)
    if spec is None:
        return "Tipo de meta desconhecido."
    if period not in spec["periods"]:
        if spec["periods"] == [None]:
            return f"A meta “{spec['label']}” não tem período."
        return f"A meta “{spec['label']}” precisa de um período: semana ou mês."
    if not 1 <= target <= MAX_TARGET:
        return "A meta deve ser um número positivo."
    if period == "week" and metric in ("active_days",) and target > 7:
        return "Uma semana tem 7 dias."
    if period == "month" and metric == "active_days" and target > 31:
        return "Um mês tem no máximo 31 dias."
    if metric == "streak" and target > 3650:
        return "Escolha uma sequência de até 3650 dias."
    return None


def period_bounds(period: str, today: date) -> tuple[date, date]:
    """Início e fim (inclusive) do período que contém `today`. Semana: segunda a domingo."""
    if period == "week":
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=6)
    start = today.replace(day=1)
    nxt = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
    return start, nxt - timedelta(days=1)


def previous_period(period: str, start: date) -> date:
    """Início do período anterior ao que começa em `start`."""
    if period == "week":
        return start - timedelta(days=7)
    return (start - timedelta(days=1)).replace(day=1)


def _sum(series: dict[date, int], start: date, end: date) -> int:
    return sum(c for d, c in series.items() if start <= d <= end)


def _active(series: dict[date, int], start: date, end: date) -> int:
    return sum(1 for d, c in series.items() if start <= d <= end and c > 0)


def _healthy(repos: list[Any]) -> int:
    n = 0
    for r in repos:
        health = (getattr(r, "details", None) or {}).get("health") or {}
        if health.get("score", 0) >= HEALTHY_SCORE:
            n += 1
    return n


def _own(repos: list[Any]) -> list[Any]:
    return [r for r in repos if not (r.is_fork or r.is_archived)]


def metric_value(metric: str, data: GoalData, start: date | None = None, end: date | None = None) -> int:
    """Valor da métrica. Para as periódicas, soma só o intervalo; as demais refletem o estado de hoje."""
    if metric == "commits":
        return _sum(data.commit_days, start, end)
    if metric == "contributions":
        return _sum(data.days, start, end)
    if metric == "active_days":
        return _active(data.days, start, end)
    if metric == "streak":
        return analytics.streaks(data.days, data.today)["current"]
    if metric == "stars":
        return sum(r.stars for r in _own(data.repos))
    if metric == "repos":
        return len(_own(data.repos))
    if metric == "healthy_repos":
        return _healthy(_own(data.repos))
    raise ValueError(metric)


def evaluate(metric: str, period: str | None, target: int, created: date, data: GoalData) -> dict:
    """Progresso atual e histórico de uma meta."""
    today = data.today
    if period is None:
        current = metric_value(metric, data)
        return {
            "current": current,
            "target": target,
            "pct": min(100, round(current / target * 100)),
            "status": "done" if current >= target else "open",
            "period": None,
            "history": [],
            "hits": 0,
            "period_streak": 0,
            "xp": TOTAL_GOAL_XP if current >= target else 0,
        }

    start, end = period_bounds(period, today)
    current = metric_value(metric, data, start, end)
    total_days = (end - start).days + 1
    elapsed = (today - start).days + 1
    days_left = (end - today).days
    done = current >= target
    expected = target * elapsed / total_days
    if done:
        status = "done"
    elif current + 1e-9 >= expected * 0.999:
        status = "on_track"
    else:
        status = "behind"
    need = max(0, target - current)

    # histórico: períodos já encerrados, a partir do período em que a meta foi criada
    first_start, _ = period_bounds(period, created)
    history = []
    cursor = previous_period(period, start)
    for _ in range(HISTORY_PERIODS[period]):
        if cursor < first_start:
            break
        _, cend = period_bounds(period, cursor)
        value = metric_value(metric, data, cursor, cend)
        history.append({"start": cursor.isoformat(), "value": value, "hit": value >= target})
        cursor = previous_period(period, cursor)
    history.reverse()

    hits = sum(1 for h in history if h["hit"]) + (1 if done else 0)
    run = 1 if done else 0
    for h in reversed(history):
        if not h["hit"]:
            break
        run += 1
    return {
        "current": current,
        "target": target,
        "pct": min(100, round(current / target * 100)),
        "status": status,
        "period": {
            "kind": period,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "days_left": days_left,
            "needed_per_day": round(need / (days_left + 1), 1) if need and days_left >= 0 else 0,
        },
        "history": history,
        "hits": hits,
        "period_streak": run,
        "xp": hits * PERIOD_XP[period],
    }


# ---- conquistas ----------------------------------------------------------------------------

ACHIEVEMENTS = [
    ("streak_7", "Uma semana seguida", "7 dias seguidos com atividade.", "streak", 7),
    ("streak_30", "Mês sem faltar", "30 dias seguidos com atividade.", "streak", 30),
    ("repos_10", "Dez no catálogo", "10 repositórios próprios.", "repos", 10),
    ("repos_25", "Vinte e cinco no catálogo", "25 repositórios próprios.", "repos", 25),
    ("stars_10", "Primeiras dez estrelas", "10 estrelas somadas.", "stars", 10),
    ("stars_100", "Cem estrelas", "100 estrelas somadas.", "stars", 100),
    ("healthy_3", "Casa arrumada", "3 repositórios com nota de saúde 70 ou mais.", "healthy_repos", 3),
    ("weeks_8", "Constância", "Atividade em 8 das últimas 12 semanas.", "active_weeks_12", 8),
]


def achievements(data: GoalData) -> list[dict]:
    longest = analytics.streaks(data.days, data.today)["longest"]
    weeks = analytics.consistency(data.days, weeks=12, today=data.today)["active_weeks"]
    values = {
        "streak": longest,
        "repos": metric_value("repos", data),
        "stars": metric_value("stars", data),
        "healthy_repos": metric_value("healthy_repos", data),
        "active_weeks_12": weeks,
    }
    out = []
    for aid, title, desc, key, need in ACHIEVEMENTS:
        have = values[key]
        out.append(
            {
                "id": aid,
                "title": title,
                "description": desc,
                "earned": have >= need,
                "current": min(have, need),
                "target": need,
                "xp": ACHIEVEMENT_XP,
            }
        )
    return out


def level_info(xp: int) -> dict:
    """Nível = 1 + raiz de (xp / 100). Cada nível exige mais que o anterior."""
    level = int(math.sqrt(xp / 100)) + 1
    floor_xp = (level - 1) ** 2 * 100
    next_xp = level**2 * 100
    return {
        "xp": xp,
        "level": level,
        "level_xp": xp - floor_xp,
        "level_span": next_xp - floor_xp,
        "next_level_at": next_xp,
    }
