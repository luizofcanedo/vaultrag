import time

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import LLMConfig, User
from app.schemas import CitationOut, QueryRequest, QueryResponse
from app.security import enforce_query_rate_limit, get_current_user
from app.services.audit import write_audit_log
from app.services.budget import check_user_budget, record_usage
from app.services.llm import generate_grounded_answer
from app.services.retrieval import hybrid_search

router = APIRouter(prefix="/api/query", tags=["query"])

REFUSAL_MESSAGE = (
    "No authorized documentation found covering this topic. "
    "Either the information does not exist in the knowledge base or it belongs to a "
    "restricted department outside your access permissions."
)


async def _get_active_llm_config(db: AsyncSession) -> LLMConfig:
    cfg = await db.get(LLMConfig, 1)
    if not cfg:
        cfg = LLMConfig(
            id=1,
            provider="local-grounded",
            model_name="vaultrag-local-v1",
            temperature=0.1,
            max_tokens=1024,
            relevance_threshold=0.22,
            updated_by="system",
        )
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)
    return cfg


@router.post("", response_model=QueryResponse, dependencies=[Depends(enforce_query_rate_limit)])
async def query_knowledge_base(
    payload: QueryRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> QueryResponse:
    started = time.perf_counter()
    cfg = await _get_active_llm_config(db)

    # 1. Enforce monthly token & USD budget cap
    budget_check = await check_user_budget(db, user)
    if not budget_check.allowed:
        latency_ms = int((time.perf_counter() - started) * 1000)
        await write_audit_log(
            db,
            user_email=user.email,
            role=user.role,
            source="web",
            query_text=payload.query,
            status="blocked_budget",
            cited_documents=[],
            provider=cfg.provider,
            model_name=cfg.model_name,
            latency_ms=latency_ms,
            total_tokens=0,
            estimated_cost_usd=0.0,
            detail=budget_check.reason,
        )
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=budget_check.reason or "Monthly usage budget exceeded.",
        )

    # 2. Hybrid search with SQL-enforced department RBAC
    chunks = await hybrid_search(
        db,
        query=payload.query,
        allowed_departments=user.allowed_departments,
        top_k=payload.top_k,
        relevance_threshold=cfg.relevance_threshold,
    )

    # 3. Strict anti-hallucination refusal guardrail
    if not chunks:
        latency_ms = int((time.perf_counter() - started) * 1000)
        await write_audit_log(
            db,
            user_email=user.email,
            role=user.role,
            source="web",
            query_text=payload.query,
            status="refused_no_context",
            cited_documents=[],
            provider=cfg.provider,
            model_name=cfg.model_name,
            latency_ms=latency_ms,
            total_tokens=0,
            estimated_cost_usd=0.0,
            detail="No authorized chunks met relevance threshold.",
        )
        await db.commit()
        return QueryResponse(
            query=payload.query,
            answer=REFUSAL_MESSAGE,
            status="refused_no_context",
            refusal_reason="No authorized chunks met the relevance threshold.",
            citations=[],
            provider=cfg.provider,
            model_name=cfg.model_name,
            latency_ms=latency_ms,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            estimated_cost_usd=0.0,
            allowed_departments=user.allowed_departments,
        )

    # 4. Generate grounded answer using active LLM adapter
    try:
        gen = await generate_grounded_answer(
            provider=cfg.provider,
            model_name=cfg.model_name,
            temperature=cfg.temperature,
            max_tokens=cfg.max_tokens,
            query=payload.query,
            chunks=chunks,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"LLM provider '{cfg.provider}' returned an error: {exc}",
        ) from exc

    latency_ms = int((time.perf_counter() - started) * 1000)

    citations = [
        CitationOut(
            index=idx,
            chunk_id=ch.chunk_id,
            document_id=ch.document_id,
            document_title=ch.document_title,
            filename=ch.filename,
            department=ch.department,
            section_label=ch.section_label,
            page_number=ch.page_number,
            excerpt=ch.content,
            relevance_score=ch.relevance_score,
            vector_similarity=ch.vector_similarity,
            fts_rank=ch.fts_rank,
        )
        for idx, ch in enumerate(chunks, start=1)
    ]

    cited_doc_names = list(dict.fromkeys(c.document_title for c in citations))

    # 5. Record usage & immutable audit log
    await record_usage(
        db,
        user_id=user.id,
        user_email=user.email,
        role=user.role,
        source="web",
        provider=cfg.provider,
        model_name=cfg.model_name,
        prompt_tokens=gen.prompt_tokens,
        completion_tokens=gen.completion_tokens,
        total_tokens=gen.total_tokens,
        estimated_cost_usd=gen.estimated_cost_usd,
    )
    await write_audit_log(
        db,
        user_email=user.email,
        role=user.role,
        source="web",
        query_text=payload.query,
        status="answered",
        cited_documents=cited_doc_names,
        provider=cfg.provider,
        model_name=cfg.model_name,
        latency_ms=latency_ms,
        total_tokens=gen.total_tokens,
        estimated_cost_usd=gen.estimated_cost_usd,
    )
    await db.commit()

    return QueryResponse(
        query=payload.query,
        answer=gen.answer,
        status="answered",
        refusal_reason=None,
        citations=citations,
        provider=cfg.provider,
        model_name=cfg.model_name,
        latency_ms=latency_ms,
        prompt_tokens=gen.prompt_tokens,
        completion_tokens=gen.completion_tokens,
        total_tokens=gen.total_tokens,
        estimated_cost_usd=gen.estimated_cost_usd,
        allowed_departments=user.allowed_departments,
    )
