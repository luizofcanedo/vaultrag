"""Monthly token and USD budget enforcement and usage ledger recording."""

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BudgetLimit, UsageLedger, User


@dataclass
class BudgetCheckResult:
    allowed: bool
    reason: str | None = None
    limit_scope: str | None = None
    tokens_used: int = 0
    token_limit: int = 0
    usd_used: float = 0.0
    usd_limit: float = 0.0


def current_month_start_utc() -> datetime:
    now = datetime.now(timezone.utc)
    return datetime(now.year, now.month, 1, tzinfo=timezone.utc)


async def get_monthly_usage(
    db: AsyncSession,
    *,
    scope_type: str,
    scope_value: str,
) -> tuple[int, float]:
    """Return (total_tokens, estimated_cost_usd) for the current calendar month."""
    month_start = current_month_start_utc()
    stmt = select(
        func.coalesce(func.sum(UsageLedger.total_tokens), 0),
        func.coalesce(func.sum(UsageLedger.estimated_cost_usd), 0.0),
    ).where(UsageLedger.created_at >= month_start)

    if scope_type == "user":
        stmt = stmt.where(UsageLedger.user_email == scope_value)
    else:
        stmt = stmt.where(UsageLedger.role == scope_value)

    row = (await db.execute(stmt)).one()
    return int(row[0] or 0), float(row[1] or 0.0)


async def check_user_budget(db: AsyncSession, user: User) -> BudgetCheckResult:
    """Check user-specific cap first, then role-level monthly cap."""
    # Check user-level override if configured
    user_cap_res = await db.execute(
        select(BudgetLimit).where(
            BudgetLimit.scope_type == "user",
            BudgetLimit.scope_value == user.email,
        )
    )
    user_cap = user_cap_res.scalar_one_or_none()
    if user_cap:
        tokens_used, usd_used = await get_monthly_usage(
            db, scope_type="user", scope_value=user.email
        )
        if tokens_used >= user_cap.monthly_token_limit or usd_used >= user_cap.monthly_usd_limit:
            return BudgetCheckResult(
                allowed=False,
                reason=(
                    f"Monthly budget limit reached for user {user.email} "
                    f"({tokens_used:,}/{user_cap.monthly_token_limit:,} tokens, "
                    f"${usd_used:.4f}/${user_cap.monthly_usd_limit:.2f})."
                ),
                limit_scope=f"user:{user.email}",
                tokens_used=tokens_used,
                token_limit=user_cap.monthly_token_limit,
                usd_used=usd_used,
                usd_limit=user_cap.monthly_usd_limit,
            )

    # Check role-level monthly cap
    role_cap_res = await db.execute(
        select(BudgetLimit).where(
            BudgetLimit.scope_type == "role",
            BudgetLimit.scope_value == user.role,
        )
    )
    role_cap = role_cap_res.scalar_one_or_none()
    if role_cap:
        tokens_used, usd_used = await get_monthly_usage(
            db, scope_type="role", scope_value=user.role
        )
        if tokens_used >= role_cap.monthly_token_limit or usd_used >= role_cap.monthly_usd_limit:
            return BudgetCheckResult(
                allowed=False,
                reason=(
                    f"Monthly budget limit reached for role '{user.role}' "
                    f"({tokens_used:,}/{role_cap.monthly_token_limit:,} tokens, "
                    f"${usd_used:.4f}/${role_cap.monthly_usd_limit:.2f})."
                ),
                limit_scope=f"role:{user.role}",
                tokens_used=tokens_used,
                token_limit=role_cap.monthly_token_limit,
                usd_used=usd_used,
                usd_limit=role_cap.monthly_usd_limit,
            )

    return BudgetCheckResult(allowed=True)


async def record_usage(
    db: AsyncSession,
    *,
    user_id,
    user_email: str,
    role: str,
    source: str,
    provider: str,
    model_name: str,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    estimated_cost_usd: float,
) -> UsageLedger:
    entry = UsageLedger(
        user_id=user_id,
        user_email=user_email,
        role=role,
        source=source,
        provider=provider,
        model_name=model_name,
        prompt_tokens=prompt_tokens,
        completion_tokens=completion_tokens,
        total_tokens=total_tokens,
        estimated_cost_usd=estimated_cost_usd,
    )
    db.add(entry)
    await db.flush()
    return entry
