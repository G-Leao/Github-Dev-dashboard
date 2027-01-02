import pytest

from tests.conftest import mock_octo


async def login(client, who="tester"):
    r = await client.post("/api/v1/auth/dev-login", json={"login": who})
    assert r.status_code == 200
    return r


async def test_rotas_pessoais_exigem_login(client):
    r = await client.get("/api/v1/me/favorites")
    assert r.status_code == 401 and r.json()["error"]["code"] == "AUTH_REQUIRED"


async def test_dev_login_me_e_logout(client):
    assert (await client.get("/api/v1/auth/me")).json() == {"user": None}
    await login(client)
    assert (await client.get("/api/v1/auth/me")).json()["user"]["login"] == "tester"
    cookie = client.cookies.get("devdash_session")
    assert cookie
    await client.post("/api/v1/auth/logout")
    assert (await client.get("/api/v1/auth/me")).json() == {"user": None}


@pytest.mark.parametrize("settings_overrides", [{"dev_login_enabled": False}])
async def test_dev_login_desativado(client):
    r = await client.post("/api/v1/auth/dev-login", json={"login": "x"})
    assert r.status_code == 404
    assert (await client.get("/api/v1/auth/config")).json() == {
        "github": False,
        "dev_login": False,
        "legal_version": "2027-01-01",
    }


async def test_csrf_bloqueia_origem_estranha_com_cookie(client):
    await login(client)
    r = await client.put(
        "/api/v1/me/preferences", json={"include_forks": True}, headers={"Origin": "https://evil.example"}
    )
    assert r.status_code == 403 and r.json()["error"]["code"] == "CSRF_BLOCKED"


async def test_favoritos_crud_e_isolamento_entre_usuarios(client, gh_mock):
    mock_octo(gh_mock)
    await client.get("/api/v1/profiles/octo")
    await login(client, "alice")
    assert (await client.put("/api/v1/me/favorites/1")).status_code == 200
    assert (await client.put("/api/v1/me/favorites/9999")).status_code == 404
    favs = (await client.get("/api/v1/me/favorites")).json()["items"]
    assert [f["name"] for f in favs] == ["alpha"] and favs[0]["owner"] == "octo"
    await client.post("/api/v1/auth/logout")
    await login(client, "bob")
    assert (await client.get("/api/v1/me/favorites")).json()["items"] == []
    await client.put("/api/v1/me/favorites/2")
    await client.delete("/api/v1/me/favorites/2")
    assert (await client.get("/api/v1/me/favorites")).json()["items"] == []


async def test_historico_de_buscas_so_para_logado(client, gh_mock):
    mock_octo(gh_mock)
    await client.get("/api/v1/profiles/octo")
    await login(client)
    await client.get("/api/v1/profiles/octo")
    await client.get("/api/v1/profiles/octo")  # dentro de 1 min: não duplica
    items = (await client.get("/api/v1/me/searches")).json()["items"]
    assert [i["login"] for i in items] == ["octo"]
    await client.delete("/api/v1/me/searches")
    assert (await client.get("/api/v1/me/searches")).json()["items"] == []


async def test_importar_favoritos_do_localstorage(client, gh_mock):
    mock_octo(gh_mock)
    await login(client)
    body = {
        "items": [
            {"id": 1, "html_url": "https://github.com/octo/alpha"},
            {"id": 77, "html_url": "https://github.com/octo/ghost"},
            {"id": 5, "html_url": "http://evil/x"},
        ]
    }
    r = (await client.post("/api/v1/me/favorites/import", json=body)).json()
    assert r["imported"] == 1 and r["skipped"] == 2
    assert len((await client.get("/api/v1/me/favorites")).json()["items"]) == 1


async def test_watchlist_preferencias_exportar_e_excluir_conta(client, gh_mock):
    mock_octo(gh_mock)
    await login(client)
    assert (await client.put("/api/v1/me/watchlist/octo")).status_code == 200
    wl = (await client.get("/api/v1/me/watchlist")).json()["items"]
    assert wl[0]["login"] == "octo" and wl[0]["changes"]["stars"] == 0
    p = await client.put("/api/v1/me/preferences", json={"widgets": ["stats", "languages"], "include_forks": True})
    assert p.json()["preferences"]["widgets"] == ["stats", "languages"]
    bad = await client.put("/api/v1/me/preferences", json={"widgets": ["hack"]})
    assert bad.status_code == 422
    exp = (await client.get("/api/v1/me/export")).json()
    assert exp["user"]["login"] == "tester" and exp["watchlist"]
    assert (await client.request("DELETE", "/api/v1/me/", json={"confirm": "EXCLUIR"})).json() == {"deleted": True}
    assert (await client.get("/api/v1/auth/me")).json() == {"user": None}


@pytest.mark.parametrize("settings_overrides", [{"rate_limit_read_per_minute": 3}])
async def test_rate_limit_devolve_429_com_retry_after(client, gh_mock):
    mock_octo(gh_mock)
    codes = [(await client.get("/api/v1/profiles/octo")).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    r = await client.get("/api/v1/profiles/octo")
    assert int(r.headers["retry-after"]) >= 1 and r.json()["error"]["code"] == "RATE_LIMITED"
