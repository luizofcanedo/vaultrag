"""Idempotent database seeder for Northstar Manufacturing demo workspace."""

from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import BudgetLimit, Document, LLMConfig, User
from app.security import hash_password
from app.services.ingestion import ingest_document

DEMO_USERS = [
    {
        "email": "admin@northstar.demo",
        "full_name": "Elena Vance (Admin)",
        "password": "DemoPassword123!",
        "role": "admin",
        "allowed_departments": ["public", "finance", "sales", "engineering"],
    },
    {
        "email": "finance@northstar.demo",
        "full_name": "Marcus Chen (Finance)",
        "password": "DemoPassword123!",
        "role": "finance",
        "allowed_departments": ["public", "finance"],
    },
    {
        "email": "sales@northstar.demo",
        "full_name": "Claire Bennett (Sales)",
        "password": "DemoPassword123!",
        "role": "sales",
        "allowed_departments": ["public", "sales"],
    },
    {
        "email": "eng@northstar.demo",
        "full_name": "David Park (Engineering)",
        "password": "DemoPassword123!",
        "role": "engineering",
        "allowed_departments": ["public", "engineering"],
    },
]

DEFAULT_ROLE_BUDGETS = [
    ("role", "admin", 2_000_000, 100.0),
    ("role", "finance", 500_000, 25.0),
    ("role", "sales", 500_000, 25.0),
    ("role", "engineering", 750_000, 40.0),
]

SEED_CORPUS_SPEC = [
    ("01_info_security_and_nda_policy.md", "public"),
    ("02_employee_handbook_and_pto.md", "public"),
    ("03_pricing_and_discount_policy.md", "finance"),
    ("04_enterprise_sales_playbook.md", "sales"),
    ("05_production_and_incident_runbook.md", "engineering"),
    ("06_supplier_quality_and_procurement_sop.md", "engineering"),
]


async def seed_database(db: AsyncSession) -> None:
    """Seed users, default LLM config, role budgets, and synthetic corpus if not present."""
    # 1. Demo users
    admin_user: User | None = None
    for spec in DEMO_USERS:
        existing = (
            await db.execute(select(User).where(User.email == spec["email"]))
        ).scalar_one_or_none()
        if not existing:
            user = User(
                email=spec["email"],
                full_name=spec["full_name"],
                password_hash=hash_password(spec["password"]),
                role=spec["role"],
                allowed_departments=spec["allowed_departments"],
                is_active=True,
            )
            db.add(user)
            await db.flush()
            if spec["role"] == "admin":
                admin_user = user
        elif spec["role"] == "admin":
            admin_user = existing

    # 2. Singleton LLM Config
    llm_cfg = await db.get(LLMConfig, 1)
    if not llm_cfg:
        db.add(
            LLMConfig(
                id=1,
                provider="local-grounded",
                model_name="vaultrag-local-v1",
                temperature=0.1,
                max_tokens=1024,
                relevance_threshold=0.22,
                updated_by="system",
            )
        )

    # 3. Default monthly budgets by role
    for scope_type, scope_value, tok_limit, usd_limit in DEFAULT_ROLE_BUDGETS:
        existing_cap = (
            await db.execute(
                select(BudgetLimit).where(
                    BudgetLimit.scope_type == scope_type,
                    BudgetLimit.scope_value == scope_value,
                )
            )
        ).scalar_one_or_none()
        if not existing_cap:
            db.add(
                BudgetLimit(
                    scope_type=scope_type,
                    scope_value=scope_value,
                    monthly_token_limit=tok_limit,
                    monthly_usd_limit=usd_limit,
                )
            )

    await db.commit()

    # 4. Seed Northstar Manufacturing corpus only when knowledge base is empty
    doc_count = (await db.execute(select(func.count(Document.id)))).scalar_one()
    if doc_count == 0:
        seed_dir = Path(__file__).resolve().parent.parent / "seed_docs"
        for filename, department in SEED_CORPUS_SPEC:
            file_path = seed_dir / filename
            if not file_path.exists():
                continue
            raw_bytes = file_path.read_bytes()
            await ingest_document(
                db,
                filename=filename,
                content_type="text/markdown",
                raw_bytes=raw_bytes,
                department=department,
                uploaded_by_id=admin_user.id if admin_user else None,
            )
