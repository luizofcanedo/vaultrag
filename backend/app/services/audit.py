"""Immutable append-only audit log writer."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


async def write_audit_log(
    db: AsyncSession,
    *,
    user_email: str,
    role: str,
    source: str,
    query_text: str,
    status: str,
    cited_documents: list[str],
    provider: str,
    model_name: str,
    latency_ms: int,
    total_tokens: int = 0,
    estimated_cost_usd: float = 0.0,
    detail: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_email=user_email,
        role=role,
        source=source,
        query_text=query_text,
        status=status,
        cited_documents=cited_documents,
        provider=provider,
        model_name=model_name,
        latency_ms=latency_ms,
        total_tokens=total_tokens,
        estimated_cost_usd=estimated_cost_usd,
        detail=detail,
    )
    db.add(entry)
    await db.flush()
    return entry
