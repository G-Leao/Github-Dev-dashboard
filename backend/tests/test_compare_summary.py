"""Fase 3: resumo determinístico sem IA + fluxo de IA da comparação."""

import json

import httpx
import pytest

from app.services.compare_summary import summarize
from app.services.prompts import PROMPT_VERSION
from tests.conftest import gh_repo, mock_octo
from tests.test_ai import parse, sse_ok
from tests.test_auth_me import login

ROWS = [
    {"label": "Seguidores", "values": [1200, 300], "better": "higher"},
    {"label": "Seguindo", "values": [3, 9], "better": None},
    {"label": "Estrelas (sem forks)", "values": [6, 7], "better": "higher"},
    {"label": "Nota de apresentação do perfil", "values": [80, 80], "better": "higher"},
]


def test_resumo_conta_liderancas_empates_e_linguagens():
    summary = summarize(
        ["@octo", "@other"],
        ROWS,
        languages=[[{"name": "Python"}, {"name": "JavaScript"}], [{"name": "Python"}, {"name": "Rust"}]],
        account_age_days=[2000, 400],
    )
    assert summary["wins"] == [1, 1]
    assert summary["compared"] == 3  # "Seguindo" não tem lado melhor: fora da conta
    assert summary["ties"] == ["Nota de apresentação do perfil"]
    text = "\n".join(summary["lines"])
    assert "@octo lidera em 1 de 3 métricas comparáveis" in text
    assert "Seguidores: @octo 1.200 × @other 300" in text
    assert "Linguagens principais em comum: Python." in text
    assert "só @other: Rust" in text
    assert "está no GitHub há cerca de 4 anos a mais" in text
    assert "sem IA" in summary["note"] and "não é um veredito" in summary["note"]


def test_resumo_respeita_menor_e_melhor_e_ignora_booleanos():
    rows = [
        {"label": "Issues abertas", "values": [2, 9], "better": "lower"},
        {"label": "Testes", "values": [True, False], "better": None},
    ]
    summary = summarize(["octo/alpha", "octo/beta"], rows)
    assert summary["wins"] == [1, 0] and summary["compared"] == 1
    assert "lidera octo/alpha" in summary["lines"][1]


def test_resumo_none_sem_metrica_comparavel():
    assert summarize(["@a", "@b"], [{"label": "Seguidores", "values": [10, None], "better": "higher"}]) is None
    assert summarize(["@a", "@b"], []) is None


async def test_endpoint_devolve_resumo_e_none_quando_um_lado_falha(client, gh_mock):
    mock_octo(gh_mock)
    mock_octo(gh_mock, login="other", repos=[gh_repo(10, "solo", "other", stars=7, language="Rust")])
    body = (await client.get("/api/v1/compare/profiles", params={"a": "octo", "b": "other"})).json()
    assert body["summary"]["compared"] >= 1
    assert any("@octo" in line for line in body["summary"]["lines"])

    gh_mock.get("/users/naoexiste").mock(return_value=httpx.Response(404, json={"message": "Not Found"}))
    body = (await client.get("/api/v1/compare/profiles", params={"a": "octo", "b": "naoexiste"})).json()
    assert body["items"][1] is None and body["summary"] is None


@pytest.fixture
def gem_compare(gh_mock):
    mock_octo(gh_mock)
    mock_octo(gh_mock, login="other", repos=[gh_repo(10, "solo", "other", stars=7, language="Rust")])
    return gh_mock.route(method="POST", host="generativelanguage.googleapis.com")


async def test_ia_da_comparacao_recebe_diferencas_calculadas(client, gem_compare):
    await login(client)
    gem_compare.mock(return_value=sse_ok("Comparação pronta."))
    r = await client.post("/api/v1/ai/ask", json={"login": "octo", "kind": "compare", "other": "other"})
    assert r.status_code == 200
    assert parse(r)[-1][0] == "done"
    sent = json.loads(gem_compare.calls[0].request.content)
    system = sent["systemInstruction"]["parts"][0]["text"]
    assert "comparacao_calculada" in system and "diferenca_a_menos_b" in system
    assert "Não declare um vencedor absoluto" in system
    assert '"lado_a"' in system and '"lado_b"' in system


async def test_ia_da_comparacao_mesmo_perfil_422(client, gem_compare):
    await login(client)
    r = await client.post("/api/v1/ai/ask", json={"login": "octo", "kind": "compare", "other": "OCTO"})
    assert r.status_code == 422
    assert gem_compare.call_count == 0


@pytest.mark.parametrize("settings_overrides", [{"gemini_api_key": None}])
async def test_quota_avisa_ia_nao_configurada_sem_vazar_chave(client, gh_mock):
    mock_octo(gh_mock)
    quota = (await client.get("/api/v1/ai/quota")).json()
    assert quota["configured"] is False
    assert quota["model"]  # nome do modelo é público; a chave, nunca


def test_prompt_version_subiu_com_a_revisao_do_compare():
    assert PROMPT_VERSION == "2.1"
