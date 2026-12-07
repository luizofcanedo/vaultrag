from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

DepartmentLiteral = Literal["public", "finance", "sales", "engineering"]
RoleLiteral = Literal["admin", "finance", "sales", "engineering"]
ProviderLiteral = Literal["local-grounded", "openai", "anthropic", "gemini"]
AuditStatusLiteral = Literal["answered", "refused_no_context", "blocked_budget"]


# ---------- Auth ----------
class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=4, max_length=128)


class DemoSwitchRequest(BaseModel):
    email: EmailStr


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    full_name: str
    role: str
    allowed_departments: list[str]
    is_active: bool


class AuthSessionOut(BaseModel):
    user: UserOut
    demo_mode: bool
    demo_accounts: list[dict[str, str | list[str]]] = []


# ---------- Documents ----------
class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str
    filename: str
    content_type: str
    department: str
    file_size_bytes: int
    chunk_count: int
    created_at: datetime


class ChunkExcerptOut(BaseModel):
    chunk_id: UUID
    document_id: UUID
    document_title: str
    filename: str
    department: str
    section_label: str
    page_number: int | None
    content: str
    token_count: int


# ---------- Query / RAG ----------
class QueryRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)


class CitationOut(BaseModel):
    index: int
    chunk_id: UUID
    document_id: UUID
    document_title: str
    filename: str
    department: str
    section_label: str
    page_number: int | None
    excerpt: str
    relevance_score: float
    vector_similarity: float
    fts_rank: float


class QueryResponse(BaseModel):
    query: str
    answer: str
    status: Literal["answered", "refused_no_context"]
    refusal_reason: str | None = None
    citations: list[CitationOut]
    provider: str
    model_name: str
    latency_ms: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    allowed_departments: list[str]


# ---------- Admin: LLM Config ----------
class ProviderOptionOut(BaseModel):
    provider: ProviderLiteral
    label: str
    configured: bool
    models: list[str]
    note: str


class LLMConfigOut(BaseModel):
    provider: str
    model_name: str
    temperature: float
    max_tokens: int
    relevance_threshold: float
    updated_by: str | None
    updated_at: datetime
    available_providers: list[ProviderOptionOut]


class LLMConfigUpdate(BaseModel):
    provider: ProviderLiteral
    model_name: str = Field(min_length=2, max_length=120)
    temperature: float = Field(default=0.1, ge=0.0, le=1.0)
    max_tokens: int = Field(default=1024, ge=128, le=4096)
    relevance_threshold: float = Field(default=0.22, ge=0.05, le=0.95)


# ---------- Admin: Budgets & Usage ----------
class BudgetLimitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scope_type: str
    scope_value: str
    monthly_token_limit: int
    monthly_usd_limit: float
    current_month_tokens: int = 0
    current_month_usd: float = 0.0
    updated_at: datetime


class BudgetLimitUpsert(BaseModel):
    scope_type: Literal["role", "user"]
    scope_value: str = Field(min_length=2, max_length=255)
    monthly_token_limit: int = Field(ge=0, le=100_000_000)
    monthly_usd_limit: float = Field(ge=0.0, le=100_000.0)


class DepartmentUsageOut(BaseModel):
    role: str
    queries: int
    total_tokens: int
    estimated_cost_usd: float


class UsageOverviewOut(BaseModel):
    total_queries: int
    answered_queries: int
    refused_queries: int
    blocked_queries: int
    refusal_rate: float
    avg_latency_ms: float
    total_tokens: int
    estimated_cost_usd: float
    by_role: list[DepartmentUsageOut]


# ---------- Admin: Audit Logs ----------
class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    user_email: str
    role: str
    source: str
    query_text: str
    status: str
    cited_documents: list[str]
    provider: str
    model_name: str
    latency_ms: int
    total_tokens: int
    estimated_cost_usd: float
    detail: str | None


class AuditLogPageOut(BaseModel):
    total: int
    items: list[AuditLogOut]


# ---------- Admin: MCP API Keys ----------
class MCPKeyCreate(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    allowed_departments: list[DepartmentLiteral] = Field(min_length=1)

    @field_validator("allowed_departments")
    @classmethod
    def deduplicate_departments(cls, v: list[str]) -> list[str]:
        return list(dict.fromkeys(v))


class MCPKeyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    key_prefix: str
    allowed_departments: list[str]
    is_revoked: bool
    created_by_email: str
    created_at: datetime
    last_used_at: datetime | None


class MCPKeyCreatedOut(MCPKeyOut):
    api_key: str  # Returned once upon creation


# ---------- MCP Read-Only API ----------
class MCPSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    top_k: int = Field(default=5, ge=1, le=10)


class MCPSearchResultItem(BaseModel):
    citation: str
    document_title: str
    filename: str
    department: str
    section_label: str
    page_number: int | None
    excerpt: str
    relevance_score: float


class MCPSearchResponse(BaseModel):
    query: str
    allowed_departments: list[str]
    status: Literal["found", "refused_no_context"]
    message: str | None = None
    results: list[MCPSearchResultItem]


class MCPDocumentSummary(BaseModel):
    title: str
    filename: str
    department: str
    chunk_count: int
    created_at: datetime
