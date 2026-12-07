"""Read-only HTTP client for the VaultRAG scoped MCP API."""

import os
from typing import Any

import httpx


class VaultRAGMCPClient:
    def __init__(
        self,
        api_url: str | None = None,
        api_key: str | None = None,
        timeout: float = 15.0,
    ) -> None:
        self.api_url = (
            api_url or os.environ.get("VAULTRAG_API_URL", "http://localhost:8000")
        ).rstrip("/")
        self.api_key = (api_key or os.environ.get("VAULTRAG_MCP_API_KEY", "")).strip()
        self.timeout = timeout

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise RuntimeError(
                "VAULTRAG_MCP_API_KEY is not set. Create a scoped MCP API key in the "
                "VaultRAG Admin Console and export VAULTRAG_MCP_API_KEY."
            )
        return {
            "X-MCP-API-Key": self.api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def search_knowledge_base(self, query: str, top_k: int = 5) -> dict[str, Any]:
        clamped_k = max(1, min(int(top_k), 10))
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.api_url}/api/mcp/search",
                headers=self._headers(),
                json={"query": query, "top_k": clamped_k},
            )
            resp.raise_for_status()
            return resp.json()

    async def list_authorized_documents(self) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.get(
                f"{self.api_url}/api/mcp/documents",
                headers=self._headers(),
            )
            resp.raise_for_status()
            return resp.json()
