import httpx

from app.api.v1.compare import clean_login, split_repo
from tests.conftest import gh_repo, mock_octo


def test_clean_login_aceita_arroba_e_url():
    assert clean_login("octo") == "octo"
    assert clean_login("@Octo") == "octo"
    assert clean_login("https://github.com/Octo/") == "octo"
    assert clean_login("github.com/octo?tab=repositories") == "octo"


def test_split_repo_aceita_url_e_git():
    assert split_repo("octo/alpha") == ("octo", "alpha")
    assert split_repo("https://github.com/Octo/alpha.git") == ("octo", "alpha")
    assert split_repo("https://github.com/octo/alpha/tree/main") == ("octo", "alpha")


async def test_comparar_perfis_enriquecido(client, gh_mock):
    mock_octo(gh_mock)
    mock_octo(
        gh_mock,
        login="other",
        repos=[gh_repo(10, "solo", "other", stars=7, language="Rust")],
    )
    r = await client.get("/api/v1/compare/profiles", params={"a": "octo", "b": "other"})
    assert r.status_code == 200
    body = r.json()
    assert body["errors"] == [None, None]
    a, b = body["items"]
    # identidade e link de cada lado
    assert a["login"] == "octo" and a["name"] == "Octo Cat"
    assert a["avatar_url"] and a["html_url"] == "https://github.com/octo"
    assert a["following"] == 3 and a["created_at"].startswith("2020-01-01")
    assert a["account_age_days"] > 0
    # linguagens com percentual (sem o fork em Go)
    assert {i["name"] for i in a["languages"]} == {"Python", "JavaScript"}
    assert all("percent" in i for i in a["languages"])
    assert body["languages"][0] == a["languages"]
    assert [i["name"] for i in b["languages"]] == ["Rust"]
    # repositórios em destaque: próprios, ordenados por estrelas
    assert [t["name"] for t in a["top_repos"]] == ["alpha", "beta"]
    assert a["top_repos"][0]["description"] == "desc alpha"
    assert a["top_repos"][0]["stars"] == 5
    # linhas novas e antigas
    labels = [row["label"] for row in body["rows"]]
    assert labels[0] == "Seguidores" and "Seguindo" in labels
    assert "Idade da conta (dias)" in labels and "Forks recebidos (sem forks)" in labels
    stars = next(row for row in body["rows"] if row["label"] == "Estrelas (sem forks)")
    assert stars["values"] == [6, 7] and stars["better"] == "higher"


async def test_comparar_um_lado_inexistente_nao_apaga_o_outro(client, gh_mock):
    mock_octo(gh_mock)
    gh_mock.get("/users/naoexiste").mock(return_value=httpx.Response(404, json={"message": "Not Found"}))
    r = await client.get("/api/v1/compare/profiles", params={"a": "octo", "b": "naoexiste"})
    assert r.status_code == 200
    body = r.json()
    assert body["items"][0]["login"] == "octo"
    assert body["items"][1] is None
    assert body["errors"][0] is None
    assert body["errors"][1]["input"] == "naoexiste"
    assert body["errors"][1]["code"] == "NOT_FOUND"
    assert body["errors"][1]["status"] == 404
    assert all(row["values"][1] is None for row in body["rows"])
    assert body["languages"][1] == []


async def test_comparar_dois_lados_inexistentes(client, gh_mock):
    for login in ("fantasma1", "fantasma2"):
        gh_mock.get(f"/users/{login}").mock(return_value=httpx.Response(404, json={"message": "Not Found"}))
    r = await client.get("/api/v1/compare/profiles", params={"a": "fantasma1", "b": "fantasma2"})
    assert r.status_code == 200
    body = r.json()
    assert body["items"] == [None, None]
    assert [e["input"] for e in body["errors"]] == ["fantasma1", "fantasma2"]


async def test_comparar_mesmo_perfil_e_formato_invalido_422(client, gh_mock):
    mock_octo(gh_mock)
    same = await client.get("/api/v1/compare/profiles", params={"a": "octo", "b": "@OCTO"})
    assert same.status_code == 422
    bad = await client.get("/api/v1/compare/profiles", params={"a": "octo", "b": "inválido!"})
    assert bad.status_code == 422
    # URL colada é aceita e normalizada
    mock_octo(gh_mock, login="other", repos=[])
    ok = await client.get(
        "/api/v1/compare/profiles",
        params={"a": "https://github.com/octo", "b": "https://github.com/other/"},
    )
    assert ok.status_code == 200
    assert [s["login"] for s in ok.json()["items"]] == ["octo", "other"]


async def test_comparar_repos_um_lado_inexistente(client, gh_mock):
    mock_octo(gh_mock)
    base = "/repos/octo/alpha"
    gh_mock.get(base).mock(return_value=httpx.Response(200, json={"default_branch": "main", "description": "d"}))
    for suffix in ("/git/trees/main", "/readme", "/languages", "/commits"):
        gh_mock.get(f"{base}{suffix}").mock(return_value=httpx.Response(404, json={"message": "Not Found"}))
    r = await client.get("/api/v1/compare/repos", params={"a": "octo/alpha", "b": "octo/naoexiste"})
    assert r.status_code == 200
    body = r.json()
    assert body["items"][0]["repo"]["full_name"] == "octo/alpha"
    assert body["items"][1] is None
    assert body["errors"][1]["code"] == "NOT_FOUND"
    assert all(row["values"][1] is None for row in body["rows"])


async def test_comparar_repos_do_mesmo_dono_em_paralelo(client, gh_mock):
    # Os dois lados sincronizam o perfil do mesmo dono ao mesmo tempo; a
    # trava por login impede a disputa pelo insert do perfil.
    mock_octo(gh_mock)
    for name in ("alpha", "beta"):
        base = f"/repos/octo/{name}"
        gh_mock.get(base).mock(return_value=httpx.Response(200, json={"default_branch": "main"}))
        for suffix in ("/git/trees/main", "/readme", "/languages", "/commits"):
            gh_mock.get(f"{base}{suffix}").mock(return_value=httpx.Response(404, json={"message": "Not Found"}))
    r = await client.get("/api/v1/compare/repos", params={"a": "octo/alpha", "b": "octo/beta"})
    assert r.status_code == 200
    body = r.json()
    assert body["errors"] == [None, None]
    assert [i["repo"]["name"] for i in body["items"]] == ["alpha", "beta"]


async def test_comparar_repos_mesmo_repo_422(client, gh_mock):
    r = await client.get("/api/v1/compare/repos", params={"a": "octo/alpha", "b": "https://github.com/octo/Alpha"})
    assert r.status_code == 422
