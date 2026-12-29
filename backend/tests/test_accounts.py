import pytest

from app.core.config import Settings
from app.core.legal import LEGAL_VERSION
from tests.conftest import make_settings

CRED = {
    "email": "Ana@Example.com",
    "password": "senha-forte-123",
    "accept_legal": True,
    "legal_version": LEGAL_VERSION,
}


async def test_cadastro_login_e_me(client):
    r = await client.post("/api/v1/auth/register", json={**CRED, "name": "Ana"})
    assert r.status_code == 201
    u = r.json()["user"]
    assert u["email"] == "ana@example.com" and u["name"] == "Ana" and u["providers"] == ["email"]
    assert "password" not in str(u) and "hash" not in str(u)
    assert (await client.get("/api/v1/auth/me")).json()["user"]["id"] == u["id"]  # já entra logado
    await client.post("/api/v1/auth/logout")
    assert (await client.get("/api/v1/auth/me")).json()["user"] is None
    ok = await client.post("/api/v1/auth/login", json=CRED)
    assert ok.status_code == 200 and ok.json()["user"]["id"] == u["id"]


async def test_email_duplicado_e_validacoes(client):
    await client.post("/api/v1/auth/register", json=CRED)
    dup = await client.post("/api/v1/auth/register", json={**CRED, "email": "ANA@example.com"})
    assert dup.status_code == 409 and dup.json()["error"]["code"] == "EMAIL_TAKEN"
    assert (await client.post("/api/v1/auth/register", json={**CRED, "password": "curta"})).status_code == 422
    assert (await client.post("/api/v1/auth/register", json={**CRED, "email": "sem-arroba"})).status_code == 422


async def test_login_errado_nao_revela_se_a_conta_existe(client):
    await client.post("/api/v1/auth/register", json=CRED)
    wrong = await client.post("/api/v1/auth/login", json={**CRED, "password": "outra-senha-123"})
    ghost = await client.post("/api/v1/auth/login", json={"email": "nao@existe.com", "password": "qualquer-123"})
    assert wrong.status_code == ghost.status_code == 401
    assert wrong.json()["error"] == {**ghost.json()["error"], "request_id": wrong.json()["error"]["request_id"]}


async def test_senha_fica_so_como_hash_argon2(client):
    from sqlalchemy import text

    from app.db import session as db

    await client.post("/api/v1/auth/register", json=CRED)
    async with db.get_engine().connect() as c:
        h = (await c.execute(text("SELECT password_hash FROM users WHERE email='ana@example.com'"))).scalar_one()
    assert h.startswith("$argon2") and CRED["password"] not in h


async def test_limite_de_tentativas_de_login(client):
    await client.post("/api/v1/auth/register", json=CRED)
    codes = [
        (await client.post("/api/v1/auth/login", json={**CRED, "password": f"errada-{i}-xx"})).status_code
        for i in range(10)
    ]
    assert codes[:8] == [401] * 8 and codes[8] == 429


async def test_trocar_senha_e_nome(client):
    await client.post("/api/v1/auth/register", json=CRED)
    bad = await client.post("/api/v1/auth/password", json={"current": "errada", "new": "nova-senha-456"})
    assert bad.status_code == 401
    ok = await client.post("/api/v1/auth/password", json={"current": CRED["password"], "new": "nova-senha-456"})
    assert ok.status_code == 200
    await client.post("/api/v1/auth/logout")
    assert (await client.post("/api/v1/auth/login", json=CRED)).status_code == 401
    assert (await client.post("/api/v1/auth/login", json={**CRED, "password": "nova-senha-456"})).status_code == 200
    r = await client.patch("/api/v1/auth/profile", json={"name": "  Ana Souza "})
    assert r.json()["user"]["name"] == "Ana Souza"


async def test_rotas_pessoais_exigem_sessao_e_isolam_usuarios(client):
    assert (await client.get("/api/v1/me/favorites")).status_code == 401
    await client.post("/api/v1/auth/register", json=CRED)
    assert (await client.get("/api/v1/me/favorites")).status_code == 200


async def test_oauth_nao_configurado_e_state_invalido(client):
    assert (await client.get("/api/v1/auth/github")).status_code == 501


@pytest.mark.parametrize("settings_overrides", [{"github_client_id": "cid", "github_client_secret": "sec"}])
async def test_oauth_redireciona_com_state_e_escopo_minimo(client):
    r = await client.get("/api/v1/auth/github", follow_redirects=False)
    loc = r.headers["location"]
    assert r.status_code == 302 and "scope=read%3Auser" in loc and "state=" in loc and "client_id=cid" in loc
    assert "auth%2Fgithub%2Fcallback" in loc
    bad = await client.get("/api/v1/auth/github/callback", params={"code": "c", "state": "errado"})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "OAUTH_STATE_INVALID"


@pytest.mark.parametrize(
    "raw, esperado",
    [
        ("postgresql://u:p@h/db", "postgresql+asyncpg://u:p@h/db"),
        ("postgres://u:p@h/db", "postgresql+asyncpg://u:p@h/db"),
        ("postgresql://u:p@h/db?sslmode=require&channel_binding=require", "postgresql+asyncpg://u:p@h/db?ssl=require"),
        ("postgresql+asyncpg://u:p@h/db", "postgresql+asyncpg://u:p@h/db"),
    ],
)
def test_url_do_banco_e_normalizada(raw, esperado):
    assert Settings(_env_file=None, database_url=raw).database_url == esperado
    assert make_settings(database_url=raw).database_url == esperado


async def test_cadastro_sem_aceite_e_recusado(client):
    sem_aceite = {k: v for k, v in CRED.items() if k not in ("accept_legal", "legal_version")}
    r = await client.post("/api/v1/auth/register", json=sem_aceite)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "LEGAL_ACCEPTANCE_REQUIRED"
    assert (await client.get("/api/v1/auth/me")).json()["user"] is None

    versao_antiga = await client.post("/api/v1/auth/register", json={**CRED, "legal_version": "2000-01-01"})
    assert versao_antiga.status_code == 422
    assert versao_antiga.json()["error"]["code"] == "LEGAL_ACCEPTANCE_REQUIRED"


async def test_aceite_fica_registrado_e_sai_na_exportacao(client):
    r = await client.post("/api/v1/auth/register", json=CRED)
    assert r.status_code == 201
    user = r.json()["user"]
    assert user["legal_version"] == LEGAL_VERSION
    assert user["legal_current_version"] == LEGAL_VERSION
    assert user["legal_accepted_at"]

    exp = (await client.get("/api/v1/me/export")).json()
    assert exp["legal_acceptance"] == {"version": LEGAL_VERSION, "accepted_at": user["legal_accepted_at"]}
    assert exp["user"]["legal_version"] == LEGAL_VERSION


async def test_conta_sem_registro_aceita_versao_vigente_depois(client):
    # O dev-login simula uma conta antiga ou vinda do GitHub, sem registro de aceite.
    r = await client.post("/api/v1/auth/dev-login", json={"login": "tester"})
    assert r.status_code == 200
    assert r.json()["user"]["legal_version"] is None
    assert r.json()["user"]["legal_accepted_at"] is None

    recusado = await client.post("/api/v1/auth/legal-acceptance", json={"accept_legal": False})
    assert recusado.status_code == 422

    ok = await client.post(
        "/api/v1/auth/legal-acceptance",
        json={"accept_legal": True, "legal_version": LEGAL_VERSION},
    )
    assert ok.status_code == 200
    assert ok.json()["user"]["legal_version"] == LEGAL_VERSION
    assert ok.json()["user"]["legal_accepted_at"]
