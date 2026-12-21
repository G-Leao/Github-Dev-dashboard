import httpx
import pytest

from tests.conftest import gh_event, gh_repo, gh_user, mock_octo


async def test_overview_sincroniza_e_exclui_forks(client, gh_mock):
    mock_octo(gh_mock)
    r = await client.get("/api/v1/profiles/Octo/overview")
    assert r.status_code == 200
    body = r.json()
    assert body["totals"]["repos_loaded"] == 3 and body["totals"]["repos_counted"] == 2
    assert body["totals"]["forks_excluded"] == 1 and body["totals"]["stars"] == 6
    assert {i["name"] for i in body["languages"]["items"]} == {"Python", "JavaScript"}
    assert body["meta"]["stale"] is False


async def test_conexao_condicional_com_etag_e_304(client, gh_mock):
    mock_octo(gh_mock)
    await client.get("/api/v1/profiles/octo")  # popula o cache (ttl=0 => expira na hora)
    route = gh_mock.get("/users/octo")
    route.mock(
        side_effect=lambda req: (
            httpx.Response(304) if req.headers.get("if-none-match") == '"u1"' else httpx.Response(200, json=gh_user())
        )
    )
    r = await client.get("/api/v1/profiles/octo")
    assert r.status_code == 200 and r.json()["profile"]["login"] == "octo"
    assert route.calls.last.request.headers["if-none-match"] == '"u1"'
    assert r.json()["meta"]["stale"] is False


@pytest.mark.parametrize("settings_overrides", [{"ttl_profile": 900, "ttl_repos": 900, "ttl_events": 900}])
async def test_cache_valido_nao_chama_o_github(client, gh_mock):
    mock_octo(gh_mock)
    await client.get("/api/v1/profiles/octo")
    n = sum(r.call_count for r in gh_mock.routes)
    await client.get("/api/v1/profiles/octo")
    assert sum(r.call_count for r in gh_mock.routes) == n


async def test_stale_if_error_devolve_ultimo_dado(client, gh_mock):
    mock_octo(gh_mock)
    await client.get("/api/v1/profiles/octo")
    gh_mock.get("/users/octo").mock(return_value=httpx.Response(500))
    r = await client.get("/api/v1/profiles/octo")
    assert r.status_code == 200 and r.json()["meta"]["stale"] is True


async def test_limite_do_github_sem_cache_vira_429_tipado(client, gh_mock):
    gh_mock.get("/users/ghost").mock(
        return_value=httpx.Response(
            403, headers={"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1999999999"}, json={}
        )
    )
    r = await client.get("/api/v1/profiles/ghost")
    assert r.status_code == 429 and r.json()["error"]["code"] == "GITHUB_RATE_LIMIT"
    assert r.json()["error"]["request_id"]


async def test_usuario_inexistente_e_login_invalido(client, gh_mock):
    gh_mock.get("/users/nobody").mock(return_value=httpx.Response(404, json={}))
    assert (await client.get("/api/v1/profiles/nobody")).json()["error"]["code"] == "NOT_FOUND"
    r = await client.get("/api/v1/profiles/-bad--name")
    assert r.status_code == 422 and r.json()["error"]["code"] == "INVALID_LOGIN"


async def test_paginacao_completa_de_repositorios(client, gh_mock):
    gh_mock.get("/users/octo").mock(return_value=httpx.Response(200, json=gh_user(public_repos=130)))
    page1 = [gh_repo(i, f"r{i}") for i in range(1, 101)]
    page2 = [gh_repo(i, f"r{i}") for i in range(101, 131)]
    gh_mock.get("/users/octo/repos", params={"page": "1"}).mock(return_value=httpx.Response(200, json=page1))
    gh_mock.get("/users/octo/repos", params={"page": "2"}).mock(return_value=httpx.Response(200, json=page2))
    gh_mock.get("/users/octo/events/public").mock(return_value=httpx.Response(200, json=[]))
    r = await client.get("/api/v1/profiles/octo/overview")
    assert r.json()["totals"]["repos_loaded"] == 130 and r.json()["totals"]["truncated"] is False


async def test_eventos_acumulam_alem_da_janela_da_api(client, gh_mock):
    mock_octo(gh_mock, events=[gh_event(1, days_ago=2), gh_event(2, days_ago=3)])
    await client.get("/api/v1/profiles/octo")
    mock_octo(gh_mock, events=[gh_event(2, days_ago=3), gh_event(3, days_ago=1)])
    r = await client.get("/api/v1/profiles/octo/activity")
    w = r.json()["window"]
    assert w["events"] == 3  # 1 e 2 antigos + 3 novo, sem duplicar o 2
    assert r.json()["commits_by_repo"][0]["commits"] == 6
    assert r.json()["grid_basis"] == "events"


async def test_historico_grava_snapshot_diario(client, gh_mock):
    mock_octo(gh_mock)
    await client.get("/api/v1/profiles/octo")
    await client.get("/api/v1/profiles/octo", params={})  # segunda sync no mesmo dia faz upsert
    h = (await client.get("/api/v1/profiles/octo/history")).json()
    assert len(h["snapshots"]) == 1 and h["snapshots"][0]["total_stars"] == 6
    assert any(m["type"] == "new_repo" for m in h["milestones"]) or h["milestones"] == []


async def test_review_do_perfil(client, gh_mock):
    mock_octo(gh_mock)
    r = (await client.get("/api/v1/profiles/octo/review")).json()
    assert 0 <= r["score"] <= 100 and r["suggestions"]
    assert next(c for c in r["checks"] if c["id"] == "pinned")["max"] == 0  # sem token: não verificável


async def test_health_ready_e_validacao_de_erro_formatada(client):
    assert (await client.get("/api/v1/health")).json() == {"status": "ok"}
    assert (await client.get("/api/v1/ready")).json() == {"status": "ready"}
    r = await client.get("/api/v1/profiles/octo/history", params={"days": 1})
    assert r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR"
    assert (await client.get("/api/v1/nao-existe")).json()["error"]["code"] == "NOT_FOUND"


async def test_relatorio_do_periodo(client, gh_mock):
    mock_octo(gh_mock)
    r = await client.get("/api/v1/profiles/octo/report", params={"period": "month"})
    assert r.status_code == 200
    d = r.json()
    assert d["totals"]["pushes"] == 1 and d["totals"]["commits"] == 2 and d["delta"] is None
    assert d["history_note"] and "# Relatório de evolução: octo" in d["markdown"]
    md = await client.get("/api/v1/profiles/octo/report.md")
    assert md.status_code == 200 and "attachment" in md.headers["content-disposition"]
    assert (await client.get("/api/v1/profiles/octo/report", params={"period": "x"})).status_code == 422
