import pytest
from httpx import AsyncClient

from tests.conftest import login_as


@pytest.mark.asyncio
async def test_audit_log_filters_and_usage_overview(client: AsyncClient):
    # Generate one answered and one refused query as engineering
    await login_as(client, "eng@northstar.demo")
    await client.post(
        "/api/query",
        json={"query": "What is the SCAR closure timeline and AQL standard?"},
    )
    await client.post(
        "/api/query",
        json={"query": "What is the confidential CFO gross margin floor?"},
    )

    await login_as(client, "admin@northstar.demo")
    overview = (await client.get("/api/admin/usage")).json()
    assert overview["total_queries"] >= 2
    assert overview["answered_queries"] >= 1
    assert overview["refused_queries"] >= 1
    assert overview["total_tokens"] > 0
    assert len(overview["by_role"]) >= 1

    refused_page = (
        await client.get(
            "/api/admin/audit-logs",
            params={"status": "refused_no_context", "role": "engineering"},
        )
    ).json()
    assert refused_page["total"] >= 1
    assert all(i["status"] == "refused_no_context" for i in refused_page["items"])


@pytest.mark.asyncio
async def test_mcp_scoped_key_lifecycle_and_rbac_isolation(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")

    # Create a read-only MCP key scoped strictly to ['public', 'sales']
    created_resp = await client.post(
        "/api/admin/mcp-keys",
        json={"name": "Sales Claude Desktop", "allowed_departments": ["public", "sales"]},
    )
    assert created_resp.status_code == 201
    created = created_resp.json()
    raw_key = created["api_key"]
    key_id = created["id"]
    assert raw_key.startswith("vrag_")

    # Listing keys never returns the raw secret again
    list_resp = await client.get("/api/admin/mcp-keys")
    assert list_resp.status_code == 200
    assert all("api_key" not in item for item in list_resp.json())

    # 1. MCP list_authorized_documents returns ONLY public & sales docs
    docs_resp = await client.get(
        "/api/mcp/documents", headers={"X-MCP-API-Key": raw_key}
    )
    assert docs_resp.status_code == 200
    mcp_docs = docs_resp.json()
    assert len(mcp_docs) >= 3
    assert {d["department"] for d in mcp_docs} == {"public", "sales"}

    # 2. MCP search finds authorized Sales POC criteria
    found_resp = await client.post(
        "/api/mcp/search",
        headers={"X-MCP-API-Key": raw_key},
        json={"query": "30-day technical Proof of Concept POC entry criteria", "top_k": 3},
    )
    assert found_resp.status_code == 200
    found = found_resp.json()
    assert found["status"] == "found"
    assert len(found["results"]) >= 1
    assert all(r["department"] in {"public", "sales"} for r in found["results"])

    # 3. MCP search CANNOT access Finance gross margin policy
    refused_resp = await client.post(
        "/api/mcp/search",
        headers={"X-MCP-API-Key": raw_key},
        json={"query": "CFO blended gross margin floor and discount clawback", "top_k": 3},
    )
    assert refused_resp.status_code == 200
    refused = refused_resp.json()
    assert refused["status"] == "refused_no_context"
    assert refused["results"] == []

    # 4. Both MCP searches were logged in immutable audit trail with source='mcp'
    mcp_audit = (
        await client.get("/api/admin/audit-logs", params={"source": "mcp"})
    ).json()
    assert mcp_audit["total"] >= 2
    assert any(i["status"] == "answered" for i in mcp_audit["items"])
    assert any(i["status"] == "refused_no_context" for i in mcp_audit["items"])

    # 5. Revoking key immediately blocks further MCP requests
    rev_resp = await client.post(f"/api/admin/mcp-keys/{key_id}/revoke")
    assert rev_resp.status_code == 200
    assert rev_resp.json()["is_revoked"] is True

    denied_docs = await client.get(
        "/api/mcp/documents", headers={"X-MCP-API-Key": raw_key}
    )
    assert denied_docs.status_code == 401
    denied_search = await client.post(
        "/api/mcp/search",
        headers={"X-MCP-API-Key": raw_key},
        json={"query": "PTO days"},
    )
    assert denied_search.status_code == 401


@pytest.mark.asyncio
async def test_mcp_missing_or_invalid_key_rejected(client: AsyncClient):
    assert (await client.get("/api/mcp/documents")).status_code == 401
    assert (
        await client.post(
            "/api/mcp/search",
            headers={"X-MCP-API-Key": "vrag_invalid_key_000"},
            json={"query": "security policy"},
        )
    ).status_code == 401


@pytest.mark.asyncio
async def test_audit_log_is_append_only_no_mutation_endpoints(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    logs = (await client.get("/api/admin/audit-logs")).json()
    assert logs["total"] >= 1
    log_id = logs["items"][0]["id"]
    assert (await client.delete(f"/api/admin/audit-logs/{log_id}")).status_code in {404, 405}
    assert (await client.put(f"/api/admin/audit-logs/{log_id}", json={})).status_code in {404, 405}

