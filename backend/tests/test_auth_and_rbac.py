import pytest
from httpx import AsyncClient

from app.config import get_settings
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_health_and_security_headers(client: AsyncClient):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in resp.headers["content-security-policy"]


@pytest.mark.asyncio
async def test_login_sets_httponly_cookie_and_returns_profile(client: AsyncClient):
    resp = await client.post(
        "/api/auth/login",
        json={"email": "finance@northstar.demo", "password": "DemoPassword123!"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["user"]["email"] == "finance@northstar.demo"
    assert body["user"]["role"] == "finance"
    assert set(body["user"]["allowed_departments"]) == {"public", "finance"}

    set_cookie = resp.headers.get("set-cookie", "")
    assert "vaultrag_session=" in set_cookie
    assert "httponly" in set_cookie.lower()
    assert "samesite=lax" in set_cookie.lower()

    me_resp = await client.get("/api/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["email"] == "finance@northstar.demo"


@pytest.mark.asyncio
async def test_login_invalid_password_rejected(client: AsyncClient):
    resp = await client.post(
        "/api/auth/login",
        json={"email": "admin@northstar.demo", "password": "WrongPassword999!"},
    )
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_unauthenticated_endpoints_require_auth(client: AsyncClient):
    assert (await client.get("/api/auth/me")).status_code == 401
    assert (await client.get("/api/documents")).status_code == 401
    assert (await client.post("/api/query", json={"query": "PTO policy"})).status_code == 401
    assert (await client.get("/api/admin/usage")).status_code == 401


@pytest.mark.asyncio
async def test_non_admin_forbidden_from_admin_console(client: AsyncClient):
    await login_as(client, "sales@northstar.demo")
    assert (await client.get("/api/admin/llm-config")).status_code == 403
    assert (await client.get("/api/admin/budgets")).status_code == 403
    assert (await client.get("/api/admin/audit-logs")).status_code == 403
    assert (await client.get("/api/admin/mcp-keys")).status_code == 403


@pytest.mark.asyncio
async def test_demo_switcher_works_and_respects_demo_mode(
    client: AsyncClient, monkeypatch
):
    resp = await client.post(
        "/api/auth/demo-switch", json={"email": "eng@northstar.demo"}
    )
    assert resp.status_code == 200
    assert resp.json()["user"]["role"] == "engineering"

    bad_resp = await client.post(
        "/api/auth/demo-switch", json={"email": "attacker@evil.com"}
    )
    assert bad_resp.status_code == 400

    # Disable demo mode and confirm 403
    monkeypatch.setenv("DEMO_MODE", "false")
    get_settings.cache_clear()
    try:
        disabled_resp = await client.post(
            "/api/auth/demo-switch", json={"email": "admin@northstar.demo"}
        )
        assert disabled_resp.status_code == 403
    finally:
        monkeypatch.delenv("DEMO_MODE", raising=False)
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_logout_clears_session(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    assert (await client.get("/api/auth/me")).status_code == 200
    logout_resp = await client.post("/api/auth/logout")
    assert logout_resp.status_code == 200
    assert (await client.get("/api/auth/me")).status_code == 401


@pytest.mark.asyncio
async def test_auth_rate_limiter_returns_429_when_exceeded(
    client: AsyncClient, monkeypatch
):
    from app.security import rate_limiter

    monkeypatch.setenv("RATE_LIMIT_ENABLED", "true")
    monkeypatch.setenv("AUTH_RATE_LIMIT_PER_MIN", "3")
    get_settings.cache_clear()
    rate_limiter.reset()
    try:
        for _ in range(3):
            r = await client.post(
                "/api/auth/login",
                json={"email": "admin@northstar.demo", "password": "BadPassword!"},
            )
            assert r.status_code == 401
        blocked = await client.post(
            "/api/auth/login",
            json={"email": "admin@northstar.demo", "password": "BadPassword!"},
        )
        assert blocked.status_code == 429
    finally:
        monkeypatch.delenv("RATE_LIMIT_ENABLED", raising=False)
        monkeypatch.delenv("AUTH_RATE_LIMIT_PER_MIN", raising=False)
        get_settings.cache_clear()
        rate_limiter.reset()

