import os
from datetime import UTC, datetime, timedelta

import httpx
import pytest
import pytest_asyncio
import respx
from sqlalchemy import text

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+asyncpg://postgres@localhost:5433/devdash_test")

from app.core.config import Settings  # noqa: E402
from app.core.rate_limit import limiter  # noqa: E402
from app.db import session as db  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.main import create_app  # noqa: E402


def make_settings(**overrides) -> Settings:
    base = dict(
        env="test",
        database_url=TEST_DB,
        frontend_origin="http://localhost:5173",
        api_public_url="http://localhost:5173",
        ttl_profile=0,
        ttl_repos=0,
        ttl_events=0,
        sync_min_interval=0,
        dev_login_enabled=True,
        gemini_api_key="test-key",
        github_token=None,
        log_level="WARNING",
    )
    base.update(overrides)
    return Settings(_env_file=None, **base)


@pytest_asyncio.fixture(scope="session", autouse=True)
async def _schema():
    db.configure(TEST_DB)
    async with db.get_engine().begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    await db.dispose()
    yield


@pytest_asyncio.fixture(autouse=True)
async def _clean():
    limiter.reset()
    db.configure(TEST_DB)
    async with db.get_engine().begin() as conn:
        tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        await conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    await db.dispose()
    yield


@pytest.fixture
def settings_overrides() -> dict:
    return {}


@pytest.fixture
def settings(settings_overrides) -> Settings:
    return make_settings(**settings_overrides)


@pytest.fixture
def gh_mock():
    with respx.mock(base_url="https://api.github.com", assert_all_called=False) as mock:
        yield mock


@pytest_asyncio.fixture
async def app(settings, monkeypatch):
    monkeypatch.setattr("app.core.config.get_settings", lambda: settings)
    monkeypatch.setattr("app.api.deps.get_settings", lambda: settings)
    application = create_app(settings)
    async with application.router.lifespan_context(application):
        yield application


@pytest_asyncio.fixture
async def client(app):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport,
        base_url="http://localhost:5173",
        headers={"Origin": "http://localhost:5173"},
    ) as c:
        yield c


# ---- dados de exemplo do GitHub -------------------------------------------------------


def gh_user(login="octo", uid=1, **kw):
    return {
        "id": uid,
        "login": login,
        "name": "Octo Cat",
        "bio": "Dev",
        "avatar_url": "http://a/x.png",
        "html_url": f"https://github.com/{login}",
        "company": None,
        "location": "BR",
        "blog": "",
        "followers": 10,
        "following": 3,
        "public_repos": 3,
        "created_at": "2020-01-01T00:00:00Z",
        **kw,
    }


def gh_repo(rid, name, login="octo", stars=0, language="Python", fork=False, pushed_days=5, **kw):
    pushed = (datetime.now(UTC) - timedelta(days=pushed_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "id": rid,
        "name": name,
        "full_name": f"{login}/{name}",
        "description": f"desc {name}",
        "language": language,
        "topics": ["x"],
        "stargazers_count": stars,
        "forks_count": 0,
        "open_issues_count": 1,
        "size": 100,
        "fork": fork,
        "archived": False,
        "homepage": "",
        "html_url": f"https://github.com/{login}/{name}",
        "default_branch": "main",
        "created_at": "2022-03-01T00:00:00Z",
        "pushed_at": pushed,
        "updated_at": pushed,
        "owner": {"login": login},
        **kw,
    }


def gh_event(eid, repo="octo/alpha", etype="PushEvent", days_ago=1, commits=2):
    ts = (datetime.now(UTC) - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    payload = {"commits": [{}] * commits} if etype == "PushEvent" else {}
    return {"id": str(eid), "type": etype, "repo": {"name": repo}, "created_at": ts, "payload": payload}


def mock_octo(mock, repos=None, events=None, login="octo"):
    mock.get(f"/users/{login}").mock(
        return_value=httpx.Response(
            200,
            json=gh_user(login, uid=1 if login == "octo" else 1000 + sum(map(ord, login))),
            headers={"ETag": '"u1"', "x-ratelimit-remaining": "55", "x-ratelimit-limit": "60"},
        )
    )
    repos = (
        repos
        if repos is not None
        else [
            gh_repo(1, "alpha", login, stars=5),
            gh_repo(2, "beta", login, stars=1, language="JavaScript"),
            gh_repo(3, "forked", login, fork=True, language="Go"),
        ]
    )
    mock.get(f"/users/{login}/repos").mock(return_value=httpx.Response(200, json=repos))
    mock.get(f"/users/{login}/events/public").mock(
        return_value=httpx.Response(
            200, json=events if events is not None else [gh_event(100), gh_event(101, etype="WatchEvent")]
        )
    )
