from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models import AuditLog, BudgetLimit, LLMConfig, MCPApiKey, User, utcnow
from app.schemas import (
    AuditLogOut,
    AuditLogPageOut,
    BudgetLimitOut,
    BudgetLimitUpsert,
    DepartmentUsageOut,
    LLMConfigOut,
    LLMConfigUpdate,
    MCPKeyCreate,
    MCPKeyCreatedOut,
    MCPKeyOut,
    ProviderOptionOut,
    UsageOverviewOut,
)
from app.security import generate_mcp_api_key, require_admin
from app.services.budget import get_monthly_usage
from app.services.llm import get_available_providers, is_provider_configured

router = APIRouter(
    prefix="/api/admin",
    tags=["admin"],
    dependencies=[Depends(require_admin)],
)


# ---------- LLM Configuration & Live Model Switch ----------
@router.get("/llm-config", response_model=LLMConfigOut)
async def get_llm_config(db: AsyncSession = Depends(get_db)) -> LLMConfigOut:
    cfg = await db.get(LLMConfig, 1)
    if not cfg:
        cfg = LLMConfig(id=1)
        db.add(cfg)
        await db.commit()
        await db.refresh(cfg)

    return LLMConfigOut(
        provider=cfg.provider,
        model_name=cfg.model_name,
        temperature=cfg.temperature,
        max_tokens=cfg.max_tokens,
        relevance_threshold=cfg.relevance_threshold,
        updated_by=cfg.updated_by,
        updated_at=cfg.updated_at,
        available_providers=[
            ProviderOptionOut(**p) for p in get_available_providers()
        ],
    )


@router.put("/llm-config", response_model=LLMConfigOut)
async def update_llm_config(
    payload: LLMConfigUpdate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> LLMConfigOut:
    if payload.provider != "local-grounded" and not is_provider_configured(payload.provider):
        env_var_map = {
            "openai": "OPENAI_API_KEY",
            "anthropic": "ANTHROPIC_API_KEY",
            "gemini": "GEMINI_API_KEY",
        }
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Provider '{payload.provider}' is not configured. "
                f"Set {env_var_map[payload.provider]} in the backend environment first."
            ),
        )

    cfg = await db.get(LLMConfig, 1)
    if not cfg:
        cfg = LLMConfig(id=1)
        db.add(cfg)

    cfg.provider = payload.provider
    cfg.model_name = payload.model_name
    cfg.temperature = payload.temperature
    cfg.max_tokens = payload.max_tokens
    cfg.relevance_threshold = payload.relevance_threshold
    cfg.updated_by = admin.email
    cfg.updated_at = utcnow()
    await db.commit()
    await db.refresh(cfg)

    return LLMConfigOut(
        provider=cfg.provider,
        model_name=cfg.model_name,
        temperature=cfg.temperature,
        max_tokens=cfg.max_tokens,
        relevance_threshold=cfg.relevance_threshold,
        updated_by=cfg.updated_by,
        updated_at=cfg.updated_at,
        available_providers=[
            ProviderOptionOut(**p) for p in get_available_providers()
        ],
    )


# ---------- Monthly Budget Limits ----------
@router.get("/budgets", response_model=list[BudgetLimitOut])
async def list_budgets(db: AsyncSession = Depends(get_db)) -> list[BudgetLimitOut]:
    rows = (
        await db.execute(
            select(BudgetLimit).order_by(BudgetLimit.scope_type.asc(), BudgetLimit.scope_value.asc())
        )
    ).scalars().all()

    results: list[BudgetLimitOut] = []
    for cap in rows:
        tokens_used, usd_used = await get_monthly_usage(
            db, scope_type=cap.scope_type, scope_value=cap.scope_value
        )
        results.append(
            BudgetLimitOut(
                id=cap.id,
                scope_type=cap.scope_type,
                scope_value=cap.scope_value,
                monthly_token_limit=cap.monthly_token_limit,
                monthly_usd_limit=cap.monthly_usd_limit,
                current_month_tokens=tokens_used,
                current_month_usd=round(usd_used, 6),
                updated_at=cap.updated_at,
            )
        )
    return results


@router.put("/budgets", response_model=BudgetLimitOut)
async def upsert_budget(
    payload: BudgetLimitUpsert,
    db: AsyncSession = Depends(get_db),
) -> BudgetLimitOut:
    scope_val = payload.scope_value.strip().lower()
    existing = (
        await db.execute(
            select(BudgetLimit).where(
                BudgetLimit.scope_type == payload.scope_type,
                BudgetLimit.scope_value == scope_val,
            )
        )
    ).scalar_one_or_none()

    if existing:
        existing.monthly_token_limit = payload.monthly_token_limit
        existing.monthly_usd_limit = payload.monthly_usd_limit
        existing.updated_at = utcnow()
        cap = existing
    else:
        cap = BudgetLimit(
            scope_type=payload.scope_type,
            scope_value=scope_val,
            monthly_token_limit=payload.monthly_token_limit,
            monthly_usd_limit=payload.monthly_usd_limit,
        )
        db.add(cap)

    await db.commit()
    await db.refresh(cap)

    tokens_used, usd_used = await get_monthly_usage(
        db, scope_type=cap.scope_type, scope_value=cap.scope_value
    )
    return BudgetLimitOut(
        id=cap.id,
        scope_type=cap.scope_type,
        scope_value=cap.scope_value,
        monthly_token_limit=cap.monthly_token_limit,
        monthly_usd_limit=cap.monthly_usd_limit,
        current_month_tokens=tokens_used,
        current_month_usd=round(usd_used, 6),
        updated_at=cap.updated_at,
    )


# ---------- Usage Overview ----------
@router.get("/usage", response_model=UsageOverviewOut)
async def get_usage_overview(db: AsyncSession = Depends(get_db)) -> UsageOverviewOut:
    totals_stmt = select(
        func.count(AuditLog.id),
        func.coalesce(func.avg(AuditLog.latency_ms), 0.0),
        func.coalesce(func.sum(AuditLog.total_tokens), 0),
        func.coalesce(func.sum(AuditLog.estimated_cost_usd), 0.0),
    )
    total_queries, avg_latency, total_tokens, total_usd = (
        await db.execute(totals_stmt)
    ).one()

    status_rows = (
        await db.execute(
            select(AuditLog.status, func.count(AuditLog.id)).group_by(AuditLog.status)
        )
    ).all()
    status_counts = {s: int(c) for s, c in status_rows}
    answered = status_counts.get("answered", 0)
    refused = status_counts.get("refused_no_context", 0)
    blocked = status_counts.get("blocked_budget", 0)
    refusal_rate = round((refused / total_queries) * 100.0, 1) if total_queries else 0.0

    role_rows = (
        await db.execute(
            select(
                AuditLog.role,
                func.count(AuditLog.id),
                func.coalesce(func.sum(AuditLog.total_tokens), 0),
                func.coalesce(func.sum(AuditLog.estimated_cost_usd), 0.0),
            )
            .group_by(AuditLog.role)
            .order_by(func.count(AuditLog.id).desc())
        )
    ).all()

    by_role = [
        DepartmentUsageOut(
            role=r[0],
            queries=int(r[1]),
            total_tokens=int(r[2] or 0),
            estimated_cost_usd=round(float(r[3] or 0.0), 6),
        )
        for r in role_rows
    ]

    return UsageOverviewOut(
        total_queries=int(total_queries or 0),
        answered_queries=answered,
        refused_queries=refused,
        blocked_queries=blocked,
        refusal_rate=refusal_rate,
        avg_latency_ms=round(float(avg_latency or 0.0), 1),
        total_tokens=int(total_tokens or 0),
        estimated_cost_usd=round(float(total_usd or 0.0), 6),
        by_role=by_role,
    )


# ---------- Immutable Audit Log (Read-Only) ----------
@router.get("/audit-logs", response_model=AuditLogPageOut)
async def list_audit_logs(
    status_filter: str | None = Query(default=None, alias="status"),
    role_filter: str | None = Query(default=None, alias="role"),
    source_filter: str | None = Query(default=None, alias="source"),
    q: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> AuditLogPageOut:
    filters = []
    if status_filter:
        filters.append(AuditLog.status == status_filter)
    if role_filter:
        filters.append(AuditLog.role == role_filter)
    if source_filter:
        filters.append(AuditLog.source == source_filter)
    if q:
        pattern = f"%{q.strip()}%"
        filters.append(
            AuditLog.query_text.ilike(pattern) | AuditLog.user_email.ilike(pattern)
        )

    count_stmt = select(func.count(AuditLog.id))
    data_stmt = select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit).offset(offset)
    for f in filters:
        count_stmt = count_stmt.where(f)
        data_stmt = data_stmt.where(f)

    total = int((await db.execute(count_stmt)).scalar_one() or 0)
    rows = (await db.execute(data_stmt)).scalars().all()
    return AuditLogPageOut(
        total=total,
        items=[AuditLogOut.model_validate(r) for r in rows],
    )


# ---------- Scoped MCP API Keys ----------
@router.get("/mcp-keys", response_model=list[MCPKeyOut])
async def list_mcp_keys(db: AsyncSession = Depends(get_db)) -> list[MCPKeyOut]:
    rows = (
        await db.execute(select(MCPApiKey).order_by(desc(MCPApiKey.created_at)))
    ).scalars().all()
    return [MCPKeyOut.model_validate(k) for k in rows]


@router.post("/mcp-keys", response_model=MCPKeyCreatedOut, status_code=status.HTTP_201_CREATED)
async def create_mcp_key(
    payload: MCPKeyCreate,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
) -> MCPKeyCreatedOut:
    raw_key, key_prefix, key_hash = generate_mcp_api_key()
    key_obj = MCPApiKey(
        name=payload.name.strip(),
        key_prefix=key_prefix,
        key_hash=key_hash,
        allowed_departments=list(payload.allowed_departments),
        is_revoked=False,
        created_by_email=admin.email,
    )
    db.add(key_obj)
    await db.commit()
    await db.refresh(key_obj)

    return MCPKeyCreatedOut(
        id=key_obj.id,
        name=key_obj.name,
        key_prefix=key_obj.key_prefix,
        allowed_departments=key_obj.allowed_departments,
        is_revoked=key_obj.is_revoked,
        created_by_email=key_obj.created_by_email,
        created_at=key_obj.created_at,
        last_used_at=key_obj.last_used_at,
        api_key=raw_key,
    )


@router.post("/mcp-keys/{key_id}/revoke", response_model=MCPKeyOut)
async def revoke_mcp_key(
    key_id: UUID,
    db: AsyncSession = Depends(get_db),
) -> MCPKeyOut:
    key_obj = await db.get(MCPApiKey, key_id)
    if not key_obj:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="MCP API key not found.",
        )
    key_obj.is_revoked = True
    await db.commit()
    await db.refresh(key_obj)
    return MCPKeyOut.model_validate(key_obj)
