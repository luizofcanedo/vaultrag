import pytest
from httpx import AsyncClient

from app.config import get_settings
from app.services import llm as llm_service
from tests.conftest import login_as


@pytest.mark.asyncio
async def test_budget_limit_blocks_with_429_and_logs_audit(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")

    # Set a strict 0-token user override cap for sales@northstar.demo
    cap_resp = await client.put(
        "/api/admin/budgets",
        json={
            "scope_type": "user",
            "scope_value": "sales@northstar.demo",
            "monthly_token_limit": 0,
            "monthly_usd_limit": 0.0,
        },
    )
    assert cap_resp.status_code == 200

    # Sales query must now be blocked with 429
    await login_as(client, "sales@northstar.demo")
    blocked = await client.post(
        "/api/query",
        json={"query": "What is the MEDDPICC scorecard requirement?"},
    )
    assert blocked.status_code == 429
    assert "budget limit reached" in blocked.json()["detail"].lower()

    # Restore generous cap for sales user so subsequent tests succeed
    await login_as(client, "admin@northstar.demo")
    restore = await client.put(
        "/api/admin/budgets",
        json={
            "scope_type": "user",
            "scope_value": "sales@northstar.demo",
            "monthly_token_limit": 1_000_000,
            "monthly_usd_limit": 50.0,
        },
    )
    assert restore.status_code == 200

    # Verify blocked_budget entry is present in immutable audit log
    audit = await client.get("/api/admin/audit-logs", params={"status": "blocked_budget"})
    assert audit.status_code == 200
    assert audit.json()["total"] >= 1
    assert any(
        item["user_email"] == "sales@northstar.demo" for item in audit.json()["items"]
    )


@pytest.mark.asyncio
async def test_list_budgets_returns_monthly_utilization(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    resp = await client.get("/api/admin/budgets")
    assert resp.status_code == 200
    items = resp.json()
    assert len(items) >= 4
    assert any(b["scope_type"] == "role" and b["scope_value"] == "finance" for b in items)


@pytest.mark.asyncio
async def test_live_model_switch_persists_in_database(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")

    update = await client.put(
        "/api/admin/llm-config",
        json={
            "provider": "local-grounded",
            "model_name": "vaultrag-local-v1",
            "temperature": 0.25,
            "max_tokens": 768,
            "relevance_threshold": 0.24,
        },
    )
    assert update.status_code == 200
    assert update.json()["temperature"] == 0.25
    assert update.json()["max_tokens"] == 768

    fetched = await client.get("/api/admin/llm-config")
    assert fetched.status_code == 200
    assert fetched.json()["temperature"] == 0.25
    assert fetched.json()["max_tokens"] == 768
    assert fetched.json()["updated_by"] == "admin@northstar.demo"

    # Reset back to default threshold
    await client.put(
        "/api/admin/llm-config",
        json={
            "provider": "local-grounded",
            "model_name": "vaultrag-local-v1",
            "temperature": 0.1,
            "max_tokens": 1024,
            "relevance_threshold": 0.22,
        },
    )


@pytest.mark.asyncio
async def test_switch_to_unconfigured_cloud_provider_rejected(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    resp = await client.put(
        "/api/admin/llm-config",
        json={
            "provider": "openai",
            "model_name": "gpt-4o-mini",
            "temperature": 0.1,
            "max_tokens": 1024,
            "relevance_threshold": 0.22,
        },
    )
    assert resp.status_code == 400
    assert "OPENAI_API_KEY" in resp.json()["detail"]


@pytest.mark.asyncio
async def test_switch_to_configured_openai_adapter_executes_cleanly(
    client: AsyncClient, monkeypatch
):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-mock-key")
    get_settings.cache_clear()

    async def fake_openai(query, chunks, model_name, temperature, max_tokens):
        return llm_service.LLMGenerationResult(
            answer="Mutual NDA confidentiality obligations survive for 5 years [1].",
            prompt_tokens=320,
            completion_tokens=24,
            total_tokens=344,
            estimated_cost_usd=0.000062,
        )

    monkeypatch.setattr(llm_service, "_call_openai", fake_openai)

    try:
        await login_as(client, "admin@northstar.demo")
        sw = await client.put(
            "/api/admin/llm-config",
            json={
                "provider": "openai",
                "model_name": "gpt-4o-mini",
                "temperature": 0.1,
                "max_tokens": 1024,
                "relevance_threshold": 0.22,
            },
        )
        assert sw.status_code == 200

        q = await client.post(
            "/api/query",
            json={"query": "How long do Mutual NDA confidentiality obligations survive?"},
        )
        assert q.status_code == 200
        body = q.json()
        assert body["provider"] == "openai"
        assert body["model_name"] == "gpt-4o-mini"
        assert "[1]" in body["answer"]
        assert body["total_tokens"] == 344
    finally:
        # Restore local-grounded mode
        await login_as(client, "admin@northstar.demo")
        await client.put(
            "/api/admin/llm-config",
            json={
                "provider": "local-grounded",
                "model_name": "vaultrag-local-v1",
                "temperature": 0.1,
                "max_tokens": 1024,
                "relevance_threshold": 0.22,
            },
        )
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        get_settings.cache_clear()
