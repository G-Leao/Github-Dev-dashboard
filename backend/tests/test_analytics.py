from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace as NS

from app.services import analytics


def repo(id_, lang, fork=False, archived=False, year=2022):
    return NS(
        id=id_,
        language=lang,
        is_fork=fork,
        is_archived=archived,
        created_at_gh=datetime(year, 1, 1, tzinfo=UTC),
        stars=id_,
        forks=0,
    )


def test_language_stats_ignora_forks_e_arquivados_por_padrao():
    repos = [repo(1, "Python"), repo(2, "Python"), repo(3, "Go", fork=True), repo(4, "C", archived=True)]
    out = analytics.language_stats(repos)
    assert out["basis"] == "repos" and out["repos_considered"] == 2
    assert out["items"] == [{"name": "Python", "value": 2, "percent": 100}]
    assert {i["name"] for i in analytics.language_stats(repos, include_forks=True)["items"]} == {"Python", "Go", "C"}


def test_language_stats_usa_bytes_quando_disponivel():
    repos = [repo(1, "Python"), repo(2, "JavaScript")]
    out = analytics.language_stats(repos, {1: {"Python": 300}, 2: {"JavaScript": 100, "CSS": 100}})
    assert out["basis"] == "bytes"
    assert out["items"][0] == {"name": "Python", "value": 300, "percent": 60}


def test_streaks_atual_e_maior():
    today = date(2026, 12, 17)
    days = {today - timedelta(days=i): 1 for i in (0, 1, 2)} | {today - timedelta(days=i): 2 for i in (10, 11, 12, 13)}
    s = analytics.streaks(days, today)
    assert s == {"current": 3, "longest": 4, "active_days": 7}


def test_streak_atual_comeca_ontem_se_hoje_sem_atividade():
    today = date(2026, 12, 17)
    days = {today - timedelta(days=1): 1, today - timedelta(days=2): 1}
    assert analytics.streaks(days, today)["current"] == 2


def test_activity_grid_tem_8_semanas_x_7_dias_e_marca_futuro():
    today = date(2026, 12, 17)  # quinta-feira
    ev = [NS(created_at=datetime(2026, 12, 17, 10, tzinfo=UTC), type="PushEvent")] * 3
    grid = analytics.activity_grid(ev, 8, today)
    assert len(grid) == 8 and all(len(c) == 7 for c in grid)
    flat = [d for col in grid for d in col]
    assert next(d for d in flat if d["date"] == "2026-12-17")["count"] == 3
    assert [d["future"] for d in grid[-1]] == [False] * 5 + [True] * 2  # dom..qui passado, sex-sáb futuro


def test_commits_by_repo_conta_so_push():
    ev = [
        NS(type="PushEvent", repo_full_name="o/a", commit_count=3),
        NS(type="WatchEvent", repo_full_name="o/a", commit_count=0),
        NS(type="PushEvent", repo_full_name="o/b", commit_count=0),
    ]
    out = analytics.commits_by_repo(ev)
    assert out[0] == {"repo": "o/a", "name": "a", "commits": 3}
    assert out[1]["commits"] == 1  # push sem contagem vale 1


def test_consistency():
    today = date(2026, 12, 17)
    days = {today - timedelta(days=7 * w): 1 for w in range(0, 26)}
    c = analytics.consistency(days, 52, today)
    assert c["active_weeks"] == 26 and c["ratio"] == 0.5
