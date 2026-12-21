import base64
from datetime import UTC, datetime

import httpx

from app.services import repo_health as rh
from tests.conftest import mock_octo

META = {
    "description": "d",
    "topics": ["a", "b", "c"],
    "license": {"spdx_id": "MIT"},
    "homepage": "https://x",
    "archived": False,
    "pushed_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "open_issues_count": 2,
}
PATHS = [
    ".github/workflows/ci.yml",
    "src/a.py",
    "tests/test_a.py",
    "package-lock.json",
    ".gitignore",
    "README.md",
    "eslint.config.js",
    "Dockerfile",
    "package.json",
]
README = "# Titulo\n## Instalação\ntexto\n![img](a.png)\n## Uso\n### x\n" + "x" * 1600


def test_score_repo_completo_soma_100():
    s = rh.extract_signals(META, PATHS, README, commits_90d=10)
    out = rh.score_repo(s)
    assert out["score"] == 100 and out["suggestions"] == []
    assert [c["max"] for c in out["categories"]] == [30, 25, 30, 15]


def test_score_repo_vazio_e_sugestoes_priorizadas():
    meta = {
        **META,
        "description": None,
        "topics": [],
        "license": None,
        "homepage": None,
        "pushed_at": "2020-01-01T00:00:00Z",
    }
    s = rh.extract_signals(meta, [], None, None)
    out = rh.score_repo(s)
    assert out["score"] < 15
    assert any("testes" in t.lower() for t in out["suggestions"])


def test_detect_stack_de_manifestos():
    files = {
        "package.json": '{"dependencies":{"react":"^19","recharts":"3"},"devDependencies":{"vite":"8","eslint":"9"}}',
        "pyproject.toml": '[project]\nname="x"\ndependencies=["fastapi>=0.1","SQLAlchemy[asyncio]>=2"]\n',
        "requirements.txt": "# c\npytest==8\nhttpx>=0.2\n",
    }
    st = rh.detect_stack(files, PATHS, {"Python": 800, "JavaScript": 200})
    assert {"React", "Recharts", "Vite", "ESLint", "FastAPI", "SQLAlchemy", "pytest", "httpx"} <= set(st["frameworks"])
    assert {"Docker", "GitHub Actions"} <= set(st["tools"]) and st["languages"][0]["percent"] == 80


def _b64(t):
    return {"content": base64.b64encode(t.encode()).decode(), "size": len(t)}


async def test_endpoint_de_analise_aprofundada_e_cache_por_push(client, gh_mock):
    mock_octo(gh_mock)
    base = "/repos/octo/alpha"
    meta_route = gh_mock.get(base).mock(return_value=httpx.Response(200, json={**META, "default_branch": "main"}))
    gh_mock.get(f"{base}/git/trees/main").mock(
        return_value=httpx.Response(
            200, json={"tree": [{"path": p, "type": "blob"} for p in PATHS], "truncated": False}
        )
    )
    gh_mock.get(f"{base}/readme").mock(return_value=httpx.Response(200, json=_b64(README)))
    gh_mock.get(f"{base}/languages").mock(return_value=httpx.Response(200, json={"Python": 900, "CSS": 100}))
    gh_mock.get(f"{base}/commits").mock(return_value=httpx.Response(200, json=[{}] * 7))
    gh_mock.get(f"{base}/contents/package.json").mock(
        return_value=httpx.Response(200, json=_b64('{"dependencies":{"react":"1"}}'))
    )
    r = await client.get("/api/v1/repos/octo/alpha/analysis")
    assert r.status_code == 200
    body = r.json()
    assert body["health"]["score"] == 100 and "React" in body["stack"]["frameworks"]
    assert body["disclaimer"]
    r2 = await client.get("/api/v1/repos/octo/alpha/analysis")
    assert r2.json()["analyzed_at"] == body["analyzed_at"]  # reaproveitou o resultado salvo
    st = (await client.get("/api/v1/profiles/octo/stack")).json()
    assert st["analyzed_repos"] == 1 and st["frameworks"][0]["name"] == "React"
    assert meta_route.call_count == 1


async def test_repo_inexistente_404(client, gh_mock):
    mock_octo(gh_mock)
    r = await client.get("/api/v1/repos/octo/naoexiste/analysis")
    assert r.status_code == 404


async def test_comparar_perfis(client, gh_mock):
    mock_octo(gh_mock)
    mock_octo(gh_mock, login="other", repos=[])
    r = (await client.get("/api/v1/compare/profiles", params={"a": "octo", "b": "other"})).json()
    assert [s["login"] for s in r["items"]] == ["octo", "other"]
    assert r["rows"][0]["label"] == "Seguidores" and len(r["rows"][0]["values"]) == 2
    bad = await client.get("/api/v1/compare/repos", params={"a": "semformato", "b": "o/n"})
    assert bad.status_code == 422
