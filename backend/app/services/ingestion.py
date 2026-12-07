"""Document parsing, section-aware chunking, and pgvector + tsvector ingestion."""

import hashlib
import io
import re
from dataclasses import dataclass
from uuid import UUID

from pypdf import PdfReader
from sqlalchemy import func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import VALID_DEPARTMENTS, Document, DocumentChunk
from app.services.embeddings import embed_text, estimate_token_count


@dataclass
class ParsedChunk:
    chunk_index: int
    section_label: str
    page_number: int | None
    content: str
    token_count: int


def parse_pdf_bytes(raw_bytes: bytes) -> list[tuple[str, int | None, str]]:
    """Extract text page-by-page from a PDF document."""
    reader = PdfReader(io.BytesIO(raw_bytes))
    sections: list[tuple[str, int | None, str]] = []
    for page_idx, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()
        if text:
            sections.append((f"Page {page_idx}", page_idx, text))
    return sections


def parse_markdown_or_text(text: str) -> list[tuple[str, int | None, str]]:
    """Split Markdown or plain text by headings, preserving clean § section labels."""
    lines = text.splitlines()
    sections: list[tuple[str, int | None, str]] = []
    current_heading = "Overview"
    current_lines: list[str] = []
    section_num = 0

    heading_re = re.compile(r"^(#{1,3})\s+(.+?)\s*$")

    for line in lines:
        match = heading_re.match(line)
        if match:
            body = "\n".join(current_lines).strip()
            if body:
                label = f"§{section_num} {current_heading}" if section_num > 0 else current_heading
                sections.append((label[:180], None, body))
            section_num += 1
            current_heading = match.group(2).strip()
            current_lines = []
        else:
            current_lines.append(line)

    tail_body = "\n".join(current_lines).strip()
    if tail_body:
        label = f"§{section_num} {current_heading}" if section_num > 0 else "§1 Overview"
        sections.append((label[:180], None, tail_body))

    if not sections and text.strip():
        sections.append(("§1 Document", None, text.strip()))

    return sections


def chunk_sections(
    sections: list[tuple[str, int | None, str]],
    max_words: int = 190,
    overlap_words: int = 35,
) -> list[ParsedChunk]:
    """Chunk parsed sections while preserving section labels and page numbers."""
    chunks: list[ParsedChunk] = []
    chunk_index = 0

    for section_label, page_number, body in sections:
        # Split on blank lines first to preserve paragraph integrity
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]
        buffer_words: list[str] = []

        def flush_buffer(words_list: list[str]) -> None:
            nonlocal chunk_index
            content = " ".join(words_list).strip()
            if not content:
                return
            chunks.append(
                ParsedChunk(
                    chunk_index=chunk_index,
                    section_label=section_label,
                    page_number=page_number,
                    content=content,
                    token_count=estimate_token_count(content),
                )
            )
            chunk_index += 1

        for para in paragraphs:
            para_words = para.split()
            if len(para_words) > max_words:
                if buffer_words:
                    flush_buffer(buffer_words)
                    buffer_words = []
                start = 0
                while start < len(para_words):
                    window = para_words[start : start + max_words]
                    flush_buffer(window)
                    if start + max_words >= len(para_words):
                        break
                    start += max(1, max_words - overlap_words)
            elif len(buffer_words) + len(para_words) > max_words:
                flush_buffer(buffer_words)
                overlap = buffer_words[-overlap_words:] if overlap_words > 0 else []
                buffer_words = overlap + para_words
            else:
                buffer_words.extend(para_words)

        if buffer_words:
            flush_buffer(buffer_words)

    return chunks


def extract_title_from_text(filename: str, text: str) -> str:
    """Derive a clean human-readable document title from first H1 or filename."""
    for line in text.splitlines()[:10]:
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()[:255]
    stem = re.sub(r"\.[^.]+$", "", filename)
    stem = re.sub(r"^\d+[_-]+", "", stem)
    return stem.replace("_", " ").replace("-", " ").title()[:255]


async def ingest_document(
    db: AsyncSession,
    *,
    filename: str,
    content_type: str,
    raw_bytes: bytes,
    department: str,
    title: str | None = None,
    uploaded_by_id: UUID | None = None,
) -> Document:
    """Parse, chunk, embed, and store a document with pgvector and tsvector indexing."""
    if department not in VALID_DEPARTMENTS:
        raise ValueError(f"Unsupported department: {department}")

    ext = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if ext == "pdf" or content_type == "application/pdf":
        sections = parse_pdf_bytes(raw_bytes)
        derived_title = title or extract_title_from_text(filename, "")
    elif ext in {"md", "markdown", "txt"} or content_type.startswith("text/"):
        decoded = raw_bytes.decode("utf-8", errors="replace")
        sections = parse_markdown_or_text(decoded)
        derived_title = title or extract_title_from_text(filename, decoded)
    else:
        raise ValueError("Only .pdf, .md, and .txt files are supported.")

    parsed_chunks = chunk_sections(sections)
    if not parsed_chunks:
        raise ValueError("Document contains no extractable text content.")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    doc = Document(
        title=derived_title,
        filename=filename,
        content_type=content_type or "text/plain",
        department=department,
        file_size_bytes=len(raw_bytes),
        chunk_count=len(parsed_chunks),
        content_sha256=sha256,
        uploaded_by_id=uploaded_by_id,
    )
    db.add(doc)
    await db.flush()

    chunk_rows: list[DocumentChunk] = []
    for pc in parsed_chunks:
        # Embed section label + document title + chunk body for rich semantic retrieval
        embed_input = f"{derived_title}\n{pc.section_label}\n{pc.content}"
        vec = embed_text(embed_input)
        row = DocumentChunk(
            document_id=doc.id,
            chunk_index=pc.chunk_index,
            section_label=pc.section_label,
            page_number=pc.page_number,
            content=pc.content,
            token_count=pc.token_count,
            embedding=vec,
        )
        db.add(row)
        chunk_rows.append(row)

    await db.flush()

    # Populate PostgreSQL tsvector column using parameterized SQL expression
    for row in chunk_rows:
        fts_text = f"{derived_title} {row.section_label} {row.content}"
        await db.execute(
            update(DocumentChunk)
            .where(DocumentChunk.id == row.id)
            .values(search_vector=func.to_tsvector("english", fts_text))
        )

    await db.commit()
    await db.refresh(doc)
    return doc
