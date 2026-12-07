"""Hybrid retrieval engine combining pgvector cosine similarity and PostgreSQL FTS via RRF.

SECURITY INVARIANT:
Every SQL query strictly filters `documents.department = ANY(:allowed_departments)`.
Unauthorized chunks are excluded inside PostgreSQL and NEVER enter Python memory
or the LLM context window.
"""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.embeddings import embed_text, extract_keywords


@dataclass
class RetrievedChunk:
    chunk_id: UUID
    document_id: UUID
    document_title: str
    filename: str
    department: str
    section_label: str
    page_number: int | None
    content: str
    token_count: int
    vector_similarity: float
    fts_rank: float
    rrf_score: float
    relevance_score: float


def _build_or_tsquery(query: str) -> str:
    """Build a safe PostgreSQL OR tsquery string from extracted alphanumeric keywords."""
    keywords = extract_keywords(query)
    # Deduplicate preserving order, restrict to pure alphanumeric tokens
    unique_terms = list(dict.fromkeys(k for k in keywords if k.isalnum()))[:12]
    if not unique_terms:
        return ""
    return " | ".join(f"{term}:*" for term in unique_terms)


async def hybrid_search(
    db: AsyncSession,
    *,
    query: str,
    allowed_departments: list[str],
    top_k: int = 5,
    relevance_threshold: float = 0.22,
) -> list[RetrievedChunk]:
    """Execute RBAC-scoped hybrid retrieval (pgvector + tsvector) with Reciprocal Rank Fusion."""
    if not allowed_departments:
        return []

    query_vec = embed_text(query)
    vec_literal = "[" + ",".join(f"{v:.6f}" for v in query_vec) + "]"
    or_tsquery = _build_or_tsquery(query)
    candidate_limit = max(top_k * 4, 20)

    # 1. pgvector cosine similarity search — RBAC enforced INSIDE SQL
    vec_sql = text(
        """
        SELECT
            c.id AS chunk_id,
            c.document_id,
            d.title AS document_title,
            d.filename,
            d.department,
            c.section_label,
            c.page_number,
            c.content,
            c.token_count,
            GREATEST(0.0, 1.0 - (c.embedding <=> CAST(:qvec AS vector))) AS vector_similarity
        FROM document_chunks c
        JOIN documents d ON d.id = c.document_id
        WHERE d.department = ANY(:allowed_departments)
        ORDER BY c.embedding <=> CAST(:qvec AS vector) ASC
        LIMIT :candidate_limit
        """
    )
    vec_rows = (
        await db.execute(
            vec_sql,
            {
                "qvec": vec_literal,
                "allowed_departments": allowed_departments,
                "candidate_limit": candidate_limit,
            },
        )
    ).mappings().all()

    # 2. PostgreSQL full-text search (ts_rank_cd) — RBAC enforced INSIDE SQL
    fts_rows = []
    if or_tsquery:
        fts_sql = text(
            """
            WITH q AS (
                SELECT
                    websearch_to_tsquery('english', :raw_query) AS strict_q,
                    to_tsquery('english', :or_query) AS relaxed_q
            )
            SELECT
                c.id AS chunk_id,
                c.document_id,
                d.title AS document_title,
                d.filename,
                d.department,
                c.section_label,
                c.page_number,
                c.content,
                c.token_count,
                (
                    ts_rank_cd(c.search_vector, q.strict_q) * 2.0
                    + ts_rank_cd(c.search_vector, q.relaxed_q)
                ) AS fts_rank
            FROM document_chunks c
            JOIN documents d ON d.id = c.document_id
            CROSS JOIN q
            WHERE d.department = ANY(:allowed_departments)
              AND (c.search_vector @@ q.strict_q OR c.search_vector @@ q.relaxed_q)
            ORDER BY fts_rank DESC
            LIMIT :candidate_limit
            """
        )
        fts_rows = (
            await db.execute(
                fts_sql,
                {
                    "raw_query": query,
                    "or_query": or_tsquery,
                    "allowed_departments": allowed_departments,
                    "candidate_limit": candidate_limit,
                },
            )
        ).mappings().all()

    # 3. Reciprocal Rank Fusion (RRF, k = 60)
    rrf_k = 60.0
    merged: dict[UUID, dict] = {}

    for rank, row in enumerate(vec_rows, start=1):
        cid = row["chunk_id"]
        merged[cid] = {
            "row": row,
            "vector_similarity": float(row["vector_similarity"]),
            "fts_rank": 0.0,
            "rrf_score": 1.0 / (rrf_k + rank),
        }

    for rank, row in enumerate(fts_rows, start=1):
        cid = row["chunk_id"]
        fts_val = float(row["fts_rank"])
        if cid in merged:
            merged[cid]["fts_rank"] = fts_val
            merged[cid]["rrf_score"] += 1.0 / (rrf_k + rank)
        else:
            merged[cid] = {
                "row": row,
                "vector_similarity": 0.0,
                "fts_rank": fts_val,
                "rrf_score": 1.0 / (rrf_k + rank),
            }

    # 4. Calibrate combined relevance score (0.0 - 1.0) incorporating lexical keyword overlap
    generic_org_terms = {"northstar", "manufactur", "company", "intern", "polic"}
    raw_query_keywords = set(extract_keywords(query))
    substantive_keywords = raw_query_keywords - generic_org_terms
    eval_keywords = substantive_keywords or raw_query_keywords
    scored_chunks: list[RetrievedChunk] = []

    for item in merged.values():
        row = item["row"]
        chunk_text = f"{row['document_title']} {row['section_label']} {row['content']}"
        chunk_keywords = set(extract_keywords(chunk_text))

        if eval_keywords:
            matched_count = len(eval_keywords & chunk_keywords)
            overlap = matched_count / len(eval_keywords)
        else:
            matched_count = 0
            overlap = 0.0

        vec_sim = item["vector_similarity"]
        fts_val = item["fts_rank"]
        # Scale FTS signal by keyword coverage so a single incidental word never saturates score
        fts_norm = min(1.0, fts_val / 1.8) * min(1.0, overlap * 2.0)

        # Calibrated relevance combines cosine similarity, FTS signal, and substantive coverage
        relevance = (0.45 * vec_sim) + (0.25 * fts_norm) + (0.30 * overlap)
        # Guard against zero-vector false positives from single incidental word matches
        if vec_sim < 0.10 and overlap < 0.35:
            relevance *= 0.45
        relevance = round(min(1.0, max(0.0, relevance)), 4)

        scored_chunks.append(
            RetrievedChunk(
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                document_title=row["document_title"],
                filename=row["filename"],
                department=row["department"],
                section_label=row["section_label"],
                page_number=row["page_number"],
                content=row["content"],
                token_count=row["token_count"],
                vector_similarity=round(vec_sim, 4),
                fts_rank=round(fts_val, 4),
                rrf_score=round(item["rrf_score"], 6),
                relevance_score=relevance,
            )
        )

    # Sort primarily by combined RRF + relevance signal
    scored_chunks.sort(
        key=lambda c: (c.relevance_score * 0.65 + c.rrf_score * 12.0),
        reverse=True,
    )

    # Filter out weak/irrelevant candidates using the configured threshold
    qualified = [c for c in scored_chunks if c.relevance_score >= relevance_threshold]
    return qualified[:top_k]
