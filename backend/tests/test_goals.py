from datetime import date, timedelta
from types import SimpleNamespace

from app.services import goals as svc
from tests.conftest import gh_event, mock_octo

QUARTA = date(2026, 12, 23)  # semana: 21/12 (seg) a 27/12 (dom); mês: dezembro


def repo(stars=0, fork=False, archived=False, score=None):
    details = {"health": {"score": score}} if score is not None else None
    return SimpleNamespace(stars=stars, is_fork=fork, is_archived=archived, details=details)


def data(days=None, commits=None, repos=None, today=QUARTA):
    return svc.GoalData(today=today, days=days or {}, commit_days=commits or {}, repos=repos or [])


def test_limites_de_semana_e_mes():
    assert svc.period_bounds("week", QUARTA) == (date(2026, 12, 21), date(2026, 12, 27))
    assert svc.period_bounds("month", QUARTA) == (date(2026, 12, 1), date(2026, 12, 31))
    assert svc.period_bounds("month", date(2026, 2, 10)) == (date(2026, 2, 1), date(2026, 2, 28))
    assert svc.previous_period("week", date(2026, 12, 21)) == date(2026, 12, 14)
    assert svc.previous_period("month", date(2026, 1, 1)) == date(2025, 12, 1)


def test_validacao_das_combinacoes():
    assert svc.validate_goal("commits", "week", 20) is None
    assert svc.validate_goal("stars", None, 10) is None
    assert svc.validate_goal("stars", "week", 10) is not None  # meta total não tem período
    assert svc.validate_goal("commits", None, 10) is not None  # meta periódica precisa de período
    assert svc.validate_goal("active_days", "week", 8) is not None
    assert svc.validate_goal("commits", "week", 0) is not None
    assert svc.validate_goal("inexistente", None, 1) is not None


def test_progresso_parcial_dentro_do_ritmo():
    d = data(commits={date(2026, 12, 21): 5, date(2026, 12, 22): 4})
    ev = svc.evaluate("commits", "week", 20, date(2026, 12, 1), d)
    assert ev["current"] == 9 and ev["pct"] == 45
    assert ev["status"] == "on_track"  # na quarta (3 de 7 dias) o esperado é 8,6


def test_status_no_ritmo_e_atrasada():
    criada = date(2026, 12, 1)
    ritmo = svc.evaluate("commits", "week", 20, criada, data(commits={date(2026, 12, 21): 9}))
    assert ritmo["status"] == "on_track"
    atrasada = svc.evaluate("commits", "week", 20, criada, data(commits={date(2026, 12, 21): 2}))
    assert atrasada["status"] == "behind"
    assert atrasada["period"]["days_left"] == 4
    assert atrasada["period"]["needed_per_day"] == 3.6  # 18 restantes em 5 dias (hoje conta)
    pronta = svc.evaluate("commits", "week", 20, criada, data(commits={date(2026, 12, 22): 25}))
    assert pronta["status"] == "done" and pronta["pct"] == 100


def test_historico_conta_so_a_partir_da_criacao():
    commits = {date(2026, 12, 7): 30, date(2026, 12, 14): 30}  # semanas de 7/12 e 14/12 batem a meta
    nova = svc.evaluate("commits", "week", 20, date(2026, 12, 14), data(commits=commits))
    assert [h["start"] for h in nova["history"]] == ["2026-12-14"]  # 7/12 é anterior à criação
    antiga = svc.evaluate("commits", "week", 20, date(2026, 11, 30), data(commits=commits))
    assert [h["hit"] for h in antiga["history"]] == [False, True, True]  # 30/11, 7/12, 14/12
    assert antiga["hits"] == 2 and antiga["xp"] == 2 * svc.PERIOD_XP["week"]


def test_sequencia_de_periodos_atinge_o_periodo_atual():
    commits = {date(2026, 12, 7): 30, date(2026, 12, 14): 30, date(2026, 12, 22): 30}
    ev = svc.evaluate("commits", "week", 20, date(2026, 11, 30), data(commits=commits))
    assert ev["period_streak"] == 3  # 7/12, 14/12 e a semana atual
    sem_atual = svc.evaluate("commits", "week", 20, date(2026, 11, 30), data(commits={date(2026, 12, 14): 30}))
    assert sem_atual["period_streak"] == 1  # a semana atual ainda está aberta: a sequência não quebra antes do fim
    quebrada = svc.evaluate("commits", "week", 20, date(2026, 11, 30), data(commits={date(2026, 12, 7): 30}))
    assert quebrada["period_streak"] == 0  # 14/12 não bateu: a sequência acabou


def test_metas_totais():
    rs = [
        repo(stars=8),
        repo(stars=5, fork=True),
        repo(stars=3, archived=True),
        repo(stars=4, score=80),
        repo(score=50),
    ]
    d = data(repos=rs)
    assert svc.metric_value("stars", d) == 12  # sem fork nem arquivado
    assert svc.metric_value("repos", d) == 3
    assert svc.metric_value("healthy_repos", d) == 1
    ev = svc.evaluate("repos", None, 3, date(2026, 12, 1), d)
    assert ev["status"] == "done" and ev["xp"] == svc.TOTAL_GOAL_XP and ev["period"] is None


def test_meta_de_sequencia_usa_a_sequencia_atual():
    dias = {QUARTA - timedelta(days=i): 1 for i in range(5)}
    assert svc.metric_value("streak", data(days=dias)) == 5
    assert svc.evaluate("streak", None, 7, date(2026, 12, 1), data(days=dias))["pct"] == 71


def test_dias_ativos():
    d = data(days={date(2026, 12, 21): 3, date(2026, 12, 22): 0, date(2026, 12, 23): 1})
    assert svc.metric_value("active_days", d, date(2026, 12, 21), date(2026, 12, 27)) == 2


def test_conquistas_e_niveis():
    dias = {QUARTA - timedelta(days=i): 1 for i in range(8)}
    ach = {a["id"]: a for a in svc.achievements(data(days=dias, repos=[repo(stars=1)] * 10))}
    assert ach["streak_7"]["earned"] and not ach["streak_30"]["earned"]
    assert ach["repos_10"]["earned"] and ach["stars_10"]["earned"] and not ach["stars_100"]["earned"]
    assert ach["streak_30"]["current"] == 8 and ach["streak_30"]["target"] == 30
    assert svc.level_info(0)["level"] == 1
    assert svc.level_info(100)["level"] == 2
    assert svc.level_info(399)["level"] == 2 and svc.level_info(400)["level"] == 3
    info = svc.level_info(150)
    assert (info["level_xp"], info["level_span"], info["next_level_at"]) == (50, 300, 400)


# ---- API --------------------------------------------------------------------------------


async def entrar(client):
    r = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "g@example.com",
            "password": "senha-forte-123",
            "accept_legal": True,
            "legal_version": "2026-12-29",
        },
    )
    assert r.status_code == 201


async def test_metas_exigem_login(client):
    assert (await client.get("/api/v1/me/goals")).status_code == 401
    r = await client.post("/api/v1/me/goals", json={"login": "octo", "metric": "stars", "target": 5})
    assert r.status_code == 401


async def test_criar_listar_editar_e_remover(client, gh_mock):
    mock_octo(gh_mock, events=[gh_event(1, days_ago=0, commits=4), gh_event(2, days_ago=0, commits=3)])
    await entrar(client)
    r = await client.post(
        "/api/v1/me/goals", json={"login": "Octo", "metric": "commits", "period": "week", "target": 10}
    )
    assert r.status_code == 201, r.text
    goal = r.json()["goal"]
    assert goal["login"] == "octo" and goal["title"] == "10 commits por semana"
    assert goal["progress"]["current"] == 7

    outra = await client.post("/api/v1/me/goals", json={"login": "octo", "metric": "stars", "target": 5})
    assert outra.status_code == 201 and outra.json()["goal"]["progress"]["current"] == 6  # 5 + 1 (sem o fork)
    assert outra.json()["goal"]["progress"]["status"] == "done"

    lista = (await client.get("/api/v1/me/goals")).json()
    assert len(lista["goals"]) == 2
    assert lista["summary"]["xp"] >= 150 and lista["summary"]["level"] >= 2
    assert any(a["id"] == "stars_10" and not a["earned"] for a in lista["achievements"])
    assert {c["metric"] for c in lista["catalog"]} >= {"commits", "stars", "streak"}

    gid = goal["id"]
    ed = await client.patch(f"/api/v1/me/goals/{gid}", json={"target": 7, "title": "Ritmo bom"})
    assert ed.status_code == 200 and ed.json()["goal"]["title"] == "Ritmo bom"
    assert ed.json()["goal"]["progress"]["status"] == "done"
    assert (await client.patch(f"/api/v1/me/goals/{gid}", json={"title": None})).json()["goal"][
        "title"
    ] == "7 commits por semana"

    assert (await client.delete(f"/api/v1/me/goals/{gid}")).status_code == 200
    assert len((await client.get("/api/v1/me/goals")).json()["goals"]) == 1


async def test_validacoes_e_duplicidade(client, gh_mock):
    mock_octo(gh_mock)
    await entrar(client)
    base = {"login": "octo", "metric": "commits", "period": "week", "target": 10}
    assert (await client.post("/api/v1/me/goals", json={**base, "period": None})).status_code == 422
    assert (await client.post("/api/v1/me/goals", json={**base, "target": 0})).status_code == 422
    assert (await client.post("/api/v1/me/goals", json={**base, "metric": "xyz"})).status_code == 422
    assert (await client.post("/api/v1/me/goals", json=base)).status_code == 201
    dup = await client.post("/api/v1/me/goals", json={**base, "target": 99})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "GOAL_EXISTS"
    assert (
        await client.post("/api/v1/me/goals", json={"login": "octo", "metric": "repos", "target": 3})
    ).status_code == 201
    assert (
        await client.post("/api/v1/me/goals", json={"login": "octo", "metric": "repos", "target": 4})
    ).status_code == 409


async def test_limite_de_metas_por_usuario(client, gh_mock, monkeypatch):
    mock_octo(gh_mock)
    await entrar(client)
    monkeypatch.setattr("app.api.v1.goals.MAX_GOALS", 2)
    for metric, extra in (("stars", {}), ("repos", {}), ("streak", {})):
        r = await client.post("/api/v1/me/goals", json={"login": "octo", "metric": metric, "target": 3, **extra})
    assert r.status_code == 409 and r.json()["error"]["code"] == "GOAL_LIMIT"


async def test_metas_sao_privadas_por_usuario(client, gh_mock):
    mock_octo(gh_mock)
    await entrar(client)
    gid = (await client.post("/api/v1/me/goals", json={"login": "octo", "metric": "stars", "target": 5})).json()[
        "goal"
    ]["id"]
    await client.post("/api/v1/auth/logout")
    await client.post(
        "/api/v1/auth/register",
        json={
            "email": "outra@example.com",
            "password": "senha-forte-123",
            "accept_legal": True,
            "legal_version": "2026-12-29",
        },
    )
    assert (await client.get("/api/v1/me/goals")).json()["goals"] == []
    assert (await client.delete(f"/api/v1/me/goals/{gid}")).status_code == 404
    assert (await client.patch(f"/api/v1/me/goals/{gid}", json={"target": 1})).status_code == 404
