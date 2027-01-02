"""Cache das consultas ao GitHub: memória na frente do PostgreSQL (Fase 1 do docs/PLANO.md)."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest

from app.services.github_client import CacheEntry, GitHubClient, GitHubUnavailable
from tests.conftest import make_settings, mock_octo


class FakeStore:
    """Store em memória que conta leituras/escritas, no lugar do PostgreSQL."""

    def __init__(self, fail: bool = False):
        self.rows: dict[str, CacheEntry] = {}
        self.reads = 0
        self.writes = 0
        self.touches = 0
        self.fail = fail

    async def read(self, key):
        self.reads += 1
        if self.fail:
            raise RuntimeError("banco fora do ar")
        return self.rows.get(key)

    async def write(self, key, entry):
        self.writes += 1
        if self.fail:
            raise RuntimeError("banco fora do ar")
        self.rows[key] = entry

    async def touch(self, key, expires_at):
        self.touches += 1
        if self.fail:
            raise RuntimeError("banco fora do ar")
        if key in self.rows:
            row = self.rows[key]
            self.rows[key] = CacheEntry(row.payload, row.etag, row.fetched_at, expires_at)


def make_client(handler, store=None, **settings_kw):
    settings = make_settings(**settings_kw)
    http = httpx.AsyncClient(
        base_url="https://api.github.com",
        transport=httpx.MockTransport(handler),
    )
    return GitHubClient(settings, http=http, store=store or FakeStore())


async def test_segunda_consulta_vem_da_memoria_sem_banco_nem_github():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"login": "octo"}, headers={"ETag": '"u1"'})

    store = FakeStore()
    gh = make_client(handler, store)
    first = await gh.get("/users/octo", ttl=900)
    second = await gh.get("/users/octo", ttl=900)

    assert first.data == second.data == {"login": "octo"}
    assert len(calls) == 1  # GitHub chamado uma vez só
    assert store.reads == 1 and store.writes == 1  # segunda consulta nem leu o banco
    assert gh.cache_stats()["memory_hits"] == 1
    await gh.aclose()


async def test_cache_do_banco_popula_a_memoria_apos_reinicio():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"login": "octo"})

    store = FakeStore()
    now = datetime.now(UTC)
    store.rows["GET /users/octo?"] = CacheEntry({"login": "octo"}, '"u1"', now, now + timedelta(seconds=900))

    gh = make_client(handler, store)  # processo novo: memória vazia, banco com dado válido
    result = await gh.get("/users/octo", ttl=900)
    assert result.data == {"login": "octo"} and result.stale is False
    assert calls == []  # não chamou o GitHub

    reads = store.reads
    await gh.get("/users/octo", ttl=900)
    assert store.reads == reads  # agora vem da memória
    await gh.aclose()


async def test_304_renova_validade_sem_fingir_payload_novo():
    seen_etags = []

    def handler(request):
        seen_etags.append(request.headers.get("if-none-match"))
        if request.headers.get("if-none-match") == '"u1"':
            return httpx.Response(304)
        return httpx.Response(200, json={"login": "octo"}, headers={"ETag": '"u1"'})

    store = FakeStore()
    gh = make_client(handler, store)
    first = await gh.get("/users/octo", ttl=0)  # expira na hora: força revalidação
    second = await gh.get("/users/octo", ttl=900)

    assert seen_etags == [None, '"u1"']
    assert second.data == {"login": "octo"} and second.stale is False
    assert second.fetched_at == first.fetched_at  # payload é o mesmo de antes
    assert store.touches == 1

    third = await gh.get("/users/octo", ttl=900)  # validade renovada: memória, sem GitHub
    assert third.data == {"login": "octo"}
    assert len(seen_etags) == 2
    await gh.aclose()


async def test_stale_if_error_usa_a_reserva_da_memoria():
    responses = [
        httpx.Response(200, json={"login": "octo"}, headers={"ETag": '"u1"'}),
        httpx.Response(500),
    ]

    def handler(request):
        return responses.pop(0)

    gh = make_client(handler)
    await gh.get("/users/octo", ttl=0)
    result = await gh.get("/users/octo", ttl=900)
    assert result.data == {"login": "octo"} and result.stale is True
    await gh.aclose()


async def test_sem_cache_e_github_fora_do_ar_continua_erro_tipado():
    def handler(request):
        raise httpx.ConnectError("sem rede", request=request)

    gh = make_client(handler)
    with pytest.raises(GitHubUnavailable):
        await gh.get("/users/octo", ttl=900)
    await gh.aclose()


async def test_banco_do_cache_fora_do_ar_nao_derruba_a_consulta():
    def handler(request):
        return httpx.Response(200, json={"login": "octo"})

    gh = make_client(handler, FakeStore(fail=True))
    first = await gh.get("/users/octo", ttl=900)
    second = await gh.get("/users/octo", ttl=900)  # memória segura a segunda
    assert first.data == second.data == {"login": "octo"}
    await gh.aclose()


async def test_memoria_respeita_o_limite_lru():
    def handler(request):
        return httpx.Response(200, json={"path": request.url.path})

    store = FakeStore()
    gh = make_client(handler, store, cache_memory_max_entries=2)
    for login in ("a", "b", "c"):
        await gh.get(f"/users/{login}", ttl=900)
    assert gh.cache_stats()["memory_entries"] == 2

    reads = store.reads
    await gh.get("/users/a", ttl=900)  # "a" foi expulso da memória: lê do banco, sem GitHub
    assert store.reads == reads + 1
    await gh.aclose()


@pytest.mark.parametrize(
    "settings_overrides",
    [{"ttl_profile": 900, "ttl_repos": 900, "ttl_events": 900, "sync_min_interval": 0}],
)
async def test_sync_sem_payload_novo_nao_chama_github_e_mantem_snapshot(client, gh_mock):
    mock_octo(gh_mock)
    first = await client.get("/api/v1/profiles/octo/overview")
    assert first.status_code == 200
    calls = sum(r.call_count for r in gh_mock.routes)

    # sync_min_interval=0 força entrar na sincronização de novo; como nenhum
    # payload mudou, ela não chama o GitHub nem reescreve as tabelas.
    second = await client.get("/api/v1/profiles/octo/overview")
    assert second.status_code == 200
    assert sum(r.call_count for r in gh_mock.routes) == calls
    assert second.json()["totals"] == first.json()["totals"]

    history = (await client.get("/api/v1/profiles/octo/history")).json()
    assert len(history["snapshots"]) == 1


async def test_rate_limit_expoe_so_a_cota_do_github(client, gh_mock):
    mock_octo(gh_mock)
    await client.get("/api/v1/profiles/octo")
    body = (await client.get("/api/v1/rate-limit")).json()
    assert body["github"]["remaining"] is not None
    # Estatísticas internas do cache e o fato de haver token não são públicos.
    assert "cache" not in body
    assert "authenticated" not in body["github"]
