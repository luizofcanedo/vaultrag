import pytest
from httpx import AsyncClient

from tests.conftest import login_as


def _build_minimal_pdf(text_content: str) -> bytes:
    """Create a valid minimal single-page PDF containing the provided ASCII text."""
    escaped = text_content.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("ascii")

    objs = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n"
        ),
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        (
            f"5 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
            + stream
            + b"\nendstream endobj\n"
        ),
    ]

    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(pdf))
        pdf.extend(obj)

    xref_pos = len(pdf)
    pdf.extend(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    pdf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        pdf.extend(f"{off:010d} 00000 n \n".encode("ascii"))

    pdf.extend(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "ascii"
        )
    )
    return bytes(pdf)


@pytest.mark.asyncio
async def test_seeded_documents_filtered_by_department_rbac(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    admin_docs = (await client.get("/api/documents")).json()
    assert len(admin_docs) >= 6
    assert {"public", "finance", "sales", "engineering"} <= {d["department"] for d in admin_docs}

    await login_as(client, "finance@northstar.demo")
    fin_docs = (await client.get("/api/documents")).json()
    assert {d["department"] for d in fin_docs} == {"public", "finance"}

    await login_as(client, "sales@northstar.demo")
    sales_docs = (await client.get("/api/documents")).json()
    assert {d["department"] for d in sales_docs} == {"public", "sales"}

    await login_as(client, "eng@northstar.demo")
    eng_docs = (await client.get("/api/documents")).json()
    assert {d["department"] for d in eng_docs} == {"public", "engineering"}


@pytest.mark.asyncio
async def test_admin_upload_markdown_and_delete_lifecycle(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    md_content = (
        b"# Treasury Hedging Addendum\n\n"
        b"## 1. Foreign Exchange Collar\n\n"
        b"Northstar Treasury hedges Euro and Yen receivable exposures exceeding 500000 USD "
        b"using 90-day forward collars approved by the Treasurer.\n"
    )
    upload = await client.post(
        "/api/documents",
        files={"file": ("treasury_hedging.md", md_content, "text/markdown")},
        data={"department": "finance"},
    )
    assert upload.status_code == 201, upload.text
    doc = upload.json()
    assert doc["department"] == "finance"
    assert doc["chunk_count"] >= 1
    doc_id = doc["id"]

    # Finance can query it
    await login_as(client, "finance@northstar.demo")
    q_fin = await client.post(
        "/api/query",
        json={"query": "How does Northstar Treasury hedge Euro and Yen forward collars?"},
    )
    assert q_fin.status_code == 200
    assert q_fin.json()["status"] == "answered"
    assert any(c["document_id"] == doc_id for c in q_fin.json()["citations"])

    # Sales CANNOT see it or query it
    await login_as(client, "sales@northstar.demo")
    q_sales = await client.post(
        "/api/query",
        json={"query": "How does Northstar Treasury hedge Euro and Yen forward collars?"},
    )
    assert q_sales.status_code == 200
    assert q_sales.json()["status"] == "refused_no_context"

    # Admin deletes it
    await login_as(client, "admin@northstar.demo")
    del_resp = await client.delete(f"/api/documents/{doc_id}")
    assert del_resp.status_code == 204
    assert (await client.delete(f"/api/documents/{doc_id}")).status_code == 404


@pytest.mark.asyncio
async def test_admin_upload_txt_document(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    txt_bytes = (
        b"CNC Spindle Calibration Procedure\n\n"
        b"Spindle runout must be verified below 0.004 mm every 250 operating hours "
        b"using a certified laser interferometer.\n"
    )
    resp = await client.post(
        "/api/documents",
        files={"file": ("spindle_calibration.txt", txt_bytes, "text/plain")},
        data={"department": "engineering", "title": "CNC Spindle Calibration Note"},
    )
    assert resp.status_code == 201
    doc = resp.json()
    assert doc["title"] == "CNC Spindle Calibration Note"
    assert doc["chunk_count"] >= 1

    # Cleanup
    await client.delete(f"/api/documents/{doc['id']}")


@pytest.mark.asyncio
async def test_admin_upload_pdf_preserves_page_number(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    pdf_bytes = _build_minimal_pdf(
        "Enterprise Renewal Playbook: Renewals open 120 days prior to expiration."
    )
    resp = await client.post(
        "/api/documents",
        files={"file": ("renewal_guide.pdf", pdf_bytes, "application/pdf")},
        data={"department": "sales", "title": "Enterprise Renewal Guide PDF"},
    )
    assert resp.status_code == 201, resp.text
    doc = resp.json()
    assert doc["department"] == "sales"
    assert doc["chunk_count"] == 1

    await login_as(client, "sales@northstar.demo")
    q = await client.post(
        "/api/query",
        json={"query": "When do enterprise renewals open prior to expiration?"},
    )
    assert q.status_code == 200
    body = q.json()
    assert body["status"] == "answered"
    matched = [c for c in body["citations"] if c["document_id"] == doc["id"]]
    assert matched
    assert matched[0]["page_number"] == 1
    assert matched[0]["section_label"] == "Page 1"

    await login_as(client, "admin@northstar.demo")
    await client.delete(f"/api/documents/{doc['id']}")


@pytest.mark.asyncio
async def test_non_admin_cannot_upload_or_delete_documents(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    first_doc_id = (await client.get("/api/documents")).json()[0]["id"]

    await login_as(client, "sales@northstar.demo")
    up = await client.post(
        "/api/documents",
        files={"file": ("notes.txt", b"unauthorized upload", "text/plain")},
        data={"department": "sales"},
    )
    assert up.status_code == 403

    dele = await client.delete(f"/api/documents/{first_doc_id}")
    assert dele.status_code == 403


@pytest.mark.asyncio
async def test_rejects_unsupported_file_extensions(client: AsyncClient):
    await login_as(client, "admin@northstar.demo")
    resp = await client.post(
        "/api/documents",
        files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        data={"department": "public"},
    )
    assert resp.status_code == 400
