"""Relatório de evolução: números determinísticos do período + versão em Markdown."""

from datetime import UTC, date, datetime, timedelta

from app.services import analytics

PERIODS = {"month": 30, "quarter": 90}


def build_report(profile, repos, events, snapshots, calendar_days: dict[date, int], period: str) -> dict:
    days = PERIODS[period]
    end = datetime.now(UTC).date()
    start = end - timedelta(days=days)
    in_period = [e for e in events if e.created_at.date() >= start]
    pushes = [e for e in in_period if e.type == "PushEvent"]
    period_days = {d: c for d, c in calendar_days.items() if start <= d <= end} if calendar_days else {}
    if not period_days:
        for e in in_period:
            period_days[e.created_at.date()] = period_days.get(e.created_at.date(), 0) + 1
    snaps = [s for s in snapshots if s.snapshot_date >= start]
    base = snaps[0] if snaps else None
    last = snaps[-1] if snaps else None
    delta = None
    if base and last and base.snapshot_date != last.snapshot_date:
        delta = {
            "from": base.snapshot_date.isoformat(),
            "to": last.snapshot_date.isoformat(),
            "stars": last.total_stars - base.total_stars,
            "followers": last.followers - base.followers,
            "repos": last.public_repos - base.public_repos,
        }
    new_repos = [r for r in repos if r.created_at_gh and r.created_at_gh.date() >= start]
    active = [r for r in repos if r.pushed_at and r.pushed_at.date() >= start and not r.is_fork]
    langs_now = last.language_stats if last else []
    langs_before = base.language_stats if base else []
    top_commits = analytics.commits_by_repo(pushes, 5)
    st = analytics.streaks(period_days, end)
    data = {
        "period": period,
        "days": days,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "profile": profile.display_login,
        "totals": {
            "events": len(in_period),
            "pushes": len(pushes),
            "commits": sum(e.commit_count or 1 for e in pushes),
            "active_days": sum(1 for c in period_days.values() if c > 0),
            "repos_with_push": len(active),
            "new_repos": len(new_repos),
        },
        "delta": delta,
        "new_repos": [{"name": r.name, "language": r.language} for r in new_repos],
        "top_repos_by_commits": top_commits,
        "streaks": st,
        "languages": {"now": langs_now[:5], "before": langs_before[:5]},
        "history_note": None
        if delta
        else "O histórico salvo ainda não cobre o período inteiro; variações aparecem após novas sincronizações.",
        "events_window": analytics.activity_window(in_period),
    }
    data["markdown"] = render_markdown(data)
    return data


def render_markdown(d: dict) -> str:
    t = d["totals"]
    lines = [
        f"# Relatório de evolução: {d['profile']}",
        f"Período: {d['start']} a {d['end']} ({d['days']} dias)",
        "",
        "## Números do período",
        f"- Dias com atividade: {t['active_days']}",
        f"- Eventos públicos: {t['events']} (pushes: {t['pushes']}, commits contados: {t['commits']})",
        f"- Repositórios próprios com push: {t['repos_with_push']}",
        f"- Novos repositórios: {t['new_repos']}",
        f"- Sequência atual: {d['streaks']['current']} dia(s); maior no período: {d['streaks']['longest']}",
    ]
    if d["delta"]:
        x = d["delta"]
        lines += [
            "",
            f"## Variação entre {x['from']} e {x['to']}",
            f"- Estrelas: {x['stars']:+d}",
            f"- Seguidores: {x['followers']:+d}",
            f"- Repositórios públicos: {x['repos']:+d}",
        ]
    elif d["history_note"]:
        lines += ["", f"> {d['history_note']}"]
    if d["top_repos_by_commits"]:
        lines += ["", "## Repositórios com mais commits"] + [
            f"- {c['repo']}: {c['commits']}" for c in d["top_repos_by_commits"]
        ]
    if d["new_repos"]:
        lines += ["", "## Novos repositórios"] + [
            f"- {r['name']}" + (f" ({r['language']})" if r["language"] else "") for r in d["new_repos"]
        ]
    lines += ["", "_Números calculados a partir de dados públicos do GitHub salvos pelo Dev Dashboard._"]
    return "\n".join(lines)
