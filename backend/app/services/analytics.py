"""Cálculos determinísticos sobre os dados salvos. Sem I/O: fáceis de testar.

O modelo de IA recebe estes números prontos; ele interpreta, não calcula.
"""

from collections import Counter, defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any


def language_stats(
    repos: list[Any], bytes_by_repo: dict[int, dict[str, int]] | None = None, include_forks: bool = False, top: int = 6
) -> dict:
    """Percentual por linguagem. Usa bytes quando disponível; senão, conta repositórios.

    Por padrão ignora forks e arquivados, que distorcem o que o dev realmente escreveu.
    """
    chosen = [r for r in repos if include_forks or not (r.is_fork or r.is_archived)]
    totals: Counter = Counter()
    basis = "repos"
    if bytes_by_repo and any(bytes_by_repo.get(r.id) for r in chosen):
        basis = "bytes"
        for r in chosen:
            for lang, size in (bytes_by_repo.get(r.id) or {}).items():
                totals[lang] += size
    else:
        for r in chosen:
            if r.language:
                totals[r.language] += 1
    grand = sum(totals.values()) or 1
    items = [
        {"name": name, "value": value, "percent": round(value / grand * 100)} for name, value in totals.most_common(top)
    ]
    return {"basis": basis, "items": items, "repos_considered": len(chosen)}


def repos_by_year(repos: list[Any]) -> list[dict]:
    counts: Counter = Counter(r.created_at_gh.year for r in repos if r.created_at_gh)
    return [{"year": str(y), "repos": counts[y]} for y in sorted(counts)]


def top_repos(repos: list[Any], n: int = 5) -> list[Any]:
    return sorted(repos, key=lambda r: (r.stars, r.forks), reverse=True)[:n]


def commits_by_repo(events: list[Any], top: int = 8) -> list[dict]:
    totals: Counter = Counter()
    for e in events:
        if e.type == "PushEvent" and e.repo_full_name:
            totals[e.repo_full_name] += e.commit_count or 1
    return [{"repo": name, "name": name.split("/")[-1], "commits": c} for name, c in totals.most_common(top)]


def activity_window(events: list[Any]) -> dict:
    if not events:
        return {"first": None, "last": None, "days": 0, "events": 0}
    dates = sorted(e.created_at for e in events)
    return {
        "first": dates[0].date().isoformat(),
        "last": dates[-1].date().isoformat(),
        "days": (dates[-1].date() - dates[0].date()).days + 1,
        "events": len(events),
    }


def activity_grid(events: list[Any], weeks: int = 8, today: date | None = None) -> list[list[dict]]:
    """Grade semana x dia (domingo a sábado) contando EVENTOS de qualquer tipo."""
    today = today or datetime.now(UTC).date()
    counts: Counter = Counter(e.created_at.date() for e in events)
    # weekday(): segunda=0 ... domingo=6 -> dias desde o último domingo
    since_sunday = (today.weekday() + 1) % 7
    start = today - timedelta(days=since_sunday + (weeks - 1) * 7)
    grid = []
    for w in range(weeks):
        col = []
        for d in range(7):
            day = start + timedelta(days=w * 7 + d)
            col.append({"date": day.isoformat(), "count": counts.get(day, 0), "future": day > today})
        grid.append(col)
    return grid


def calendar_grid(days: dict[date, int], weeks: int = 53, today: date | None = None) -> list[list[dict]]:
    today = today or datetime.now(UTC).date()
    since_sunday = (today.weekday() + 1) % 7
    start = today - timedelta(days=since_sunday + (weeks - 1) * 7)
    grid = []
    for w in range(weeks):
        col = []
        for d in range(7):
            day = start + timedelta(days=w * 7 + d)
            col.append({"date": day.isoformat(), "count": days.get(day, 0), "future": day > today})
        grid.append(col)
    return grid


def streaks(days: dict[date, int], today: date | None = None) -> dict:
    """Sequência atual e maior sequência de dias com atividade."""
    today = today or datetime.now(UTC).date()
    active = sorted(d for d, c in days.items() if c > 0 and d <= today)
    longest = run = 0
    prev: date | None = None
    for d in active:
        run = run + 1 if prev and (d - prev).days == 1 else 1
        longest = max(longest, run)
        prev = d
    current = 0
    cursor = today if days.get(today, 0) > 0 else today - timedelta(days=1)
    while days.get(cursor, 0) > 0:
        current += 1
        cursor -= timedelta(days=1)
    return {"current": current, "longest": longest, "active_days": len(active)}


def distributions(timestamps: list[datetime]) -> dict:
    """Distribuição por dia da semana (segunda=0) e hora (UTC)."""
    by_weekday = [0] * 7
    by_hour = [0] * 24
    for ts in timestamps:
        by_weekday[ts.weekday()] += 1
        by_hour[ts.hour] += 1
    return {"weekday": by_weekday, "hour_utc": by_hour}


def consistency(days: dict[date, int], weeks: int = 52, today: date | None = None) -> dict:
    """Proporção de semanas (últimas N) com ao menos um dia ativo."""
    today = today or datetime.now(UTC).date()
    since_sunday = (today.weekday() + 1) % 7
    week_start = today - timedelta(days=since_sunday)
    active_weeks = 0
    for w in range(weeks):
        start = week_start - timedelta(days=7 * w)
        if any(days.get(start + timedelta(days=i), 0) > 0 for i in range(7)):
            active_weeks += 1
    active_days = sum(1 for d, c in days.items() if c > 0 and today - timedelta(days=weeks * 7) < d <= today)
    return {
        "weeks": weeks,
        "active_weeks": active_weeks,
        "ratio": round(active_weeks / weeks, 2),
        "avg_active_days_per_week": round(active_days / weeks, 1),
    }


def monthly_totals(days: dict[date, int]) -> list[dict]:
    totals: dict[str, int] = defaultdict(int)
    for d, c in days.items():
        totals[d.strftime("%Y-%m")] += c
    return [{"month": m, "count": totals[m]} for m in sorted(totals)]


def milestones(snapshots: list[Any], repos: list[Any], since: date) -> list[dict]:
    """Marcos: novos repositórios e saltos de estrelas entre snapshots consecutivos."""
    out: list[dict] = []
    for r in repos:
        if r.created_at_gh and r.created_at_gh.date() >= since:
            out.append(
                {"date": r.created_at_gh.date().isoformat(), "type": "new_repo", "label": f"Novo repositório: {r.name}"}
            )
    ordered = sorted(snapshots, key=lambda s: s.snapshot_date)
    for prev, cur in zip(ordered, ordered[1:], strict=False):
        gained = cur.total_stars - prev.total_stars
        if gained >= 5:
            out.append({"date": cur.snapshot_date.isoformat(), "type": "stars", "label": f"+{gained} estrelas"})
        gained_f = cur.followers - prev.followers
        if gained_f >= 5:
            out.append({"date": cur.snapshot_date.isoformat(), "type": "followers", "label": f"+{gained_f} seguidores"})
    return sorted(out, key=lambda m: m["date"], reverse=True)
