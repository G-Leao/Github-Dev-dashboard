from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update

from app.db import session as db
from app.models import ActivityEvent, GithubProfile
from app.services.scheduler import run_retention, run_sync_job
from tests.conftest import mock_octo
from tests.test_auth_me import login


async def test_sync_job_atualiza_perfis_vistos_e_gera_snapshot(client, app, gh_mock, settings):
    mock_octo(gh_mock)
    await client.get("/api/v1/profiles/octo")
    r = await run_sync_job(app.state.gh, settings)
    assert r == {"ok": 1, "failed": 0, "total": 1}


async def test_retencao_remove_eventos_antigos_e_preserva_favoritos(client, app, gh_mock, settings):
    mock_octo(gh_mock)
    await login(client)
    await client.get("/api/v1/profiles/octo/activity")
    async with db.session_scope() as s:
        p = (await s.execute(select(GithubProfile))).scalar_one()
        s.add(
            ActivityEvent(
                github_event_id="old",
                profile_id=p.id,
                type="PushEvent",
                repo_full_name="octo/alpha",
                created_at=datetime.now(UTC) - timedelta(days=500),
                commit_count=1,
            )
        )
    out = await run_retention(settings)
    assert out["events"] == 1
    # perfil ocioso, mas com favorito: não pode ser apagado
    repo_id = (await client.get("/api/v1/profiles/octo/repos")).json()["items"][0]["id"]
    assert (await client.put(f"/api/v1/me/favorites/{repo_id}", json={})).status_code in (200, 201, 204)
    async with db.session_scope() as s:
        await s.execute(update(GithubProfile).values(last_viewed_at=datetime.now(UTC) - timedelta(days=1000)))
    out = await run_retention(settings)
    assert out["idle_profiles"] == 0
