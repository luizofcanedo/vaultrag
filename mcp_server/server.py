"""VaultRAG Read-Only MCP Server.

Exposes two read-only tools authenticated via a department-scoped VaultRAG API key:
  - search_knowledge_base(query: str, top_k: int = 5)
  - list_authorized_documents()

All RBAC boundaries and immutable audit logging are enforced server-side by VaultRAG.
"""

import json
import os

from mcp.server.fastmcp import FastMCP

from client import VaultRAGMCPClient

mcp = FastMCP(
    "VaultRAG",
    instructions=(
        "Read-only interface to the Northstar Manufacturing private enterprise knowledge base. "
        "All search results are strictly limited to the departments permitted by your scoped API key. "
        "Always cite the returned source citations verbatim and never fabricate unsupported claims."
    ),
)

_client = VaultRAGMCPClient()


@mcp.tool()
async def search_knowledge_base(query: str, top_k: int = 5) -> str:
    """Search authorized enterprise documents using hybrid vector + full-text retrieval.

    Args:
        query: Natural-language question or search keywords.
        top_k: Maximum number of grounded excerpts to return (1-10, default 5).
    """
    data = await _client.search_knowledge_base(query=query, top_k=top_k)
    return json.dumps(data, indent=2)


@mcp.tool()
async def list_authorized_documents() -> str:
    """List document titles, departments, and chunk counts permitted for this scoped API key."""
    docs = await _client.list_authorized_documents()
    return json.dumps({"count": len(docs), "documents": docs}, indent=2)


def main() -> None:
    transport = os.environ.get("MCP_TRANSPORT", "stdio").strip().lower()
    if transport in {"streamable-http", "sse"}:
        mcp.settings.host = os.environ.get("MCP_HOST", "0.0.0.0")
        mcp.settings.port = int(os.environ.get("MCP_PORT", "8001"))
        mcp.run(transport=transport)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
