import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_finance_user_retrieves_grounded_margin_policy_with_citations(
    client: AsyncClient,
):
    await login_as(client, "finance@northstar.demo")
    resp = await client.post(
        "/api/query",
        json={
            "query": "What is our blended gross margin floor and when is CFO sign-off required for discounts?"
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "answered"
    assert "[1]" in body["answer"]
    assert "68.0%" in body["answer"] or "CFO" in body["answer"]
    assert len(body["citations"]) >= 1
    assert all(c["department"] in {"public", "finance"} for c in body["citations"])
    assert body["citations"][0]["department"] == "finance"
    assert body["total_tokens"] > 0
    assert body["latency_ms"] >= 0


@pytest.mark.asyncio
async def test_rbac_isolation_sales_cannot_retrieve_finance_margins(
    client: AsyncClient,
):
    await login_as(client, "sales@northstar.demo")
    resp = await client.post(
        "/api/query",
        json={
            "query": "What is our blended gross margin floor and CFO discount approval threshold?"
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "refused_no_context"
    assert body["citations"] == []
    assert "No authorized documentation found" in body["answer"]
    assert "68.0%" not in body["answer"]


@pytest.mark.asyncio
async def test_rbac_isolation_finance_cannot_retrieve_engineering_failover(
    client: AsyncClient,
):
    await login_as(client, "finance@northstar.demo")
    resp = await client.post(
        "/api/query",
        json={
            "query": "What patronictl switchover command promotes pg-node-02 during PostgreSQL failover?"
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "refused_no_context"
    assert body["citations"] == []
    assert "patronictl" not in body["answer"]


@pytest.mark.asyncio
async def test_engineering_user_retrieves_production_runbook(client: AsyncClient):
    await login_as(client, "eng@northstar.demo")
    resp = await client.post(
        "/api/query",
        json={
            "query": "What is the SEV-1 acknowledgment SLA and Kubernetes rollout undo command?"
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "answered"
    assert "[1]" in body["answer"]
    assert any(c["department"] == "engineering" for c in body["citations"])
    assert all(c["department"] in {"public", "engineering"} for c in body["citations"])


@pytest.mark.asyncio
async def test_chunk_excerpt_endpoint_enforces_department_rbac(client: AsyncClient):
    # Finance obtains a Finance chunk ID
    await login_as(client, "finance@northstar.demo")
    fin_resp = await client.post(
        "/api/query",
        json={"query": "What is the 68.0% blended gross margin floor?"},
    )
    fin_chunk_id = fin_resp.json()["citations"][0]["chunk_id"]

    # Finance can fetch the excerpt
    ok_excerpt = await client.get(f"/api/documents/chunks/{fin_chunk_id}")
    assert ok_excerpt.status_code == 200
    assert ok_excerpt.json()["department"] == "finance"

    # Sales attempting to fetch that Finance chunk ID directly is blocked with 403
    await login_as(client, "sales@northstar.demo")
    blocked = await client.get(f"/api/documents/chunks/{fin_chunk_id}")
    assert blocked.status_code == 403


@pytest.mark.asyncio
async def test_out_of_scope_query_triggers_strict_refusal(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    resp = await client.post(
        "/api/query",
        json={"query": "What is the current wind speed and temperature forecast on Mars?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "refused_no_context"
    assert body["citations"] == []
    assert "No authorized documentation found" in body["answer"]


@pytest.mark.asyncio
async def test_hybrid_rrf_returns_vector_and_fts_signals(client: AsyncClient):
    await login_as(client, "sales@northstar.demo")
    resp = await client.post(
        "/api/query",
        json={"query": "What are the MEDDPICC qualification standards and 30-day POC entry criteria?"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "answered"
    top = body["citations"][0]
    assert top["department"] == "sales"
    assert top["vector_similarity"] > 0
    assert top["fts_rank"] > 0
    assert top["relevance_score"] >= 0.22
