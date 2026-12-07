import time

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import Document, LLMConfig, MCPApiKey
from app.schemas import (
    MCPDocumentSummary,
    MCPSearchRequest,
    MCPSearchResponse,
    MCPSearchResultItem,
)
from app.security import enforce_query_rate_limit, get_mcp_api_key
from app.services.audit import write_audit_log
from app.services.retrieval import hybrid_search

router = APIRouter(prefix="/api/mcp", tags=["mcp"])


@router.post(
    "/search",
    response_model=MCPSearchResponse,
    dependencies=[Depends(enforce_query_rate_limit)],
)
async def mcp_search(
    payload: MCPSearchRequest,
    api_key: MCPApiKey = Depends(get_mcp_api_key),
    db: AsyncSession = Depends(get_db),
) -> MCPSearchResponse:
    """Read-only RBAC-enforced hybrid search for scoped MCP clients."""
    started = time.perf_counter()
    cfg = await db.get(LLMConfig, 1)
    threshold = cfg.relevance_threshold if cfg else 0.22

    chunks = await hybrid_search(
        db,
        query=payload.query,
        allowed_departments=api_key.allowed_departments,
        top_k=payload.top_k,
        relevance_threshold=threshold,
    )
    latency_ms = int((time.perf_counter() - started) * 1000)

    role_label = f"mcp:{'+'.join(api_key.allowed_departments)}"[:32]
    actor_label = f"mcp-key:{api_key.name}"

    if not chunks:
        await write_audit_log(
            db,
            user_email=actor_label,
            role=role_label,
            source="mcp",
            query_text=payload.query,
            status="refused_no_context",
            cited_documents=[],
            provider="mcp-retrieval",
            model_name="hybrid-rrf",
            latency_ms=latency_ms,
            detail="No authorized chunks met relevance threshold.",
        )
        await db.commit()
        return MCPSearchResponse(
            query=payload.query,
            allowed_departments=api_key.allowed_departments,
            status="refused_no_context",
            message="No authorized documentation found covering this topic.",
            results=[],
        )

    results = [
        MCPSearchResultItem(
            citation=f"[{idx}] {ch.filename} {ch.section_label}",
            document_title=ch.document_title,
            filename=ch.filename,
            department=ch.department,
            section_label=ch.section_label,
            page_number=ch.page_number,
            excerpt=ch.content,
            relevance_score=ch.relevance_score,
        )
        for idx, ch in enumerate(chunks, start=1)
    ]

    cited_titles = list(dict.fromkeys(r.document_title for r in results))
    await write_audit_log(
        db,
        user_email=actor_label,
        role=role_label,
        source="mcp",
        query_text=payload.query,
        status="answered",
        cited_documents=cited_titles,
        provider="mcp-retrieval",
        model_name="hybrid-rrf",
        latency_ms=latency_ms,
    )
    await db.commit()

    return MCPSearchResponse(
        query=payload.query,
        allowed_departments=api_key.allowed_departments,
        status="found",
        results=results,
    )


@router.get("/documents", response_model=list[MCPDocumentSummary])
async def mcp_list_documents(
    api_key: MCPApiKey = Depends(get_mcp_api_key),
    db: AsyncSession = Depends(get_db),
) -> list[MCPDocumentSummary]:
    """List only document metadata permitted by the MCP key's department scope."""
    stmt = (
        select(Document)
        .where(Document.department.in_(api_key.allowed_departments))
        .order_by(Document.department.asc(), Document.title.asc())
    )
    docs = (await db.execute(stmt)).scalars().all()
    return [
        MCPDocumentSummary(
            title=d.title,
            filename=d.filename,
            department=d.department,
            chunk_count=d.chunk_count,
            created_at=d.created_at,
        )
        for d in docs
    ]
