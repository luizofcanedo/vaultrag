
# VaultRAG — Private Enterprise Knowledge Base & Secure RAG Platform

![CI](https://img.shields.io/github/actions/workflow/status/luizofcanedo/vaultrag/ci.yml?label=CI&style=flat-square)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Async-009688?style=flat-square&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_16-pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?style=flat-square&logo=react&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)
![MCP](https://img.shields.io/badge/MCP-Read--Only_Server-0F172A?style=flat-square)

A production-oriented private enterprise knowledge platform built with **FastAPI**, **PostgreSQL (`pgvector` + Full-Text RRF)**, **React/TypeScript**, and a **read-only MCP server**—engineered for department-level RBAC, clickable source citations, anti-hallucination guardrails, live LLM switching, and spending limits.

> **Runs 100% locally out of the box — zero paid API keys required.**  
> Includes a deterministic `local-grounded` mode and pre-seeded synthetic company documents (*Northstar Manufacturing*) so you can run `docker compose up --build` and evaluate every feature immediately.

<p align="center">
  <img src="docs/media/demo-overview.gif" alt="VaultRAG Demo Overview" width="100%" />
</p>

---

## Why This Isn't a Toy RAG

Most RAG demos retrieve from an open vector store and dump chunks into an LLM prompt. **VaultRAG** is engineered around real enterprise security and governance requirements:

- **SQL-Level Department RBAC:** Access control (`public`, `finance`, `sales`, `engineering`) is enforced *inside* the PostgreSQL/pgvector retrieval query—unauthorized chunks never enter the LLM context window.
- **Hybrid Search (Vector + Full-Text RRF):** Combines `pgvector` cosine similarity with PostgreSQL `tsvector` ranking via Reciprocal Rank Fusion for reliable exact-term and semantic recall.
- **Grounded Citations & Strict Refusal:** Every answer includes clickable inline citations (`[1]`) opening the exact source excerpt—without exposing raw source downloads. Out-of-scope or unauthorized queries are explicitly refused and logged.
- **Cost Controls & Live Model Switch:** Admins can switch LLM providers (`local-grounded`, OpenAI, Anthropic Claude, Google Gemini) live without restarting containers, enforce monthly spending/token caps (`HTTP 429`), and inspect an **immutable audit log**.
- **Read-Only MCP Server:** Exposes scoped, per-department API keys so external AI tools (Claude Desktop, Cursor, etc.) can query the same RBAC-enforced knowledge base.

---

## System Architecture

<!-- ARCHITECTURE DIAGRAM: Insert clean Canva-style PNG here -->
<p align="center">
  <img src="docs/media/architecture.png" alt="VaultRAG System Architecture" width="100%" />
</p>

---

## Quickstart (1 Command, Zero API Keys)

### Prerequisites
- Docker & Docker Compose

### Run Locally
```bash
git clone https://github.com/luizofcanedo/vaultrag.git
cd vaultrag
cp .env.example .env
docker compose up --build
```

Once the containers are healthy:
- **Web App:** `http://localhost:3000` *(or `http://localhost:5173`)*
- **API Docs (OpenAPI / Swagger):** `http://localhost:8000/docs`

### Seeded Demo Accounts
When `DEMO_MODE=true` (enabled by default), you can switch roles in one click from the sidebar or log in directly:

| Role | Email | Authorized Departments | Admin Console |
| :--- | :--- | :--- | :---: |
| **Admin** | `admin@northstar.demo` | `public`, `finance`, `sales`, `engineering` | Yes |
| **Finance** | `finance@northstar.demo` | `public`, `finance` | No |
| **Sales** | `sales@northstar.demo` | `public`, `sales` | No |
| **Engineering** | `eng@northstar.demo` | `public`, `engineering` | No |

*(Check `.env.example` / seed script for default demo passwords.)*

---

## Feature Walkthrough

### 1. Grounded Q&A & Clickable Citation Drawer
Ask questions across authorized documents and verify every claim against the exact source passage, page/section reference, retrieval score, latency, and token cost.

---

### 2. Department RBAC & Anti-Hallucination Refusal
A **Sales** user asking about confidential **Finance** pricing margins receives a clean refusal—no unauthorized context ever reaches the model. Switching to **Finance** unlocks the exact same query with full citations.


---

### 3. Admin Console: Model Switch, Cost Caps & Audit Log
Manage documents, switch active LLM providers live, enforce per-role monthly USD/token limits (`HTTP 429` when exceeded), issue scoped MCP API keys, and audit every allowed, refused, or blocked query.

---

## Pluggable LLM Providers

VaultRAG works immediately with `local-grounded` mode. To enable hosted LLM providers, add any of the following keys to `.env` and switch models live from the **Admin Console**:

| Provider | Environment Variable | Example Model |
| :--- | :--- | :--- |
| **Local Grounded (Default)** | *(None required)* | `local-grounded` |
| **OpenAI** | `OPENAI_API_KEY` | `gpt-4o-mini` / `gpt-4o` |
| **Anthropic Claude** | `ANTHROPIC_API_KEY` | `claude-3-5-sonnet` |
| **Google Gemini** | `GEMINI_API_KEY` | `gemini-2.5-flash` |

---

## Read-Only MCP Server Integration

VaultRAG ships with a scoped Model Context Protocol (MCP) server exposing two read-only tools governed by the same department RBAC policies:

- `search_knowledge_base(query, top_k)` — Runs hybrid search within the API key's department scope and returns grounded excerpts with citations.
- `list_authorized_documents()` — Lists document metadata permitted for the scoped key.

### Example Client Configuration (Claude Desktop / Cursor)
Generate a scoped API key in **Admin Console → MCP Keys**, then add:

```json
{
  "mcpServers": {
    "vaultrag": {
      "command": "python",
      "args": ["mcp_server/server.py"],
      "env": {
        "VAULTRAG_API_URL": "http://localhost:8000",
        "VAULTRAG_MCP_API_KEY": "vrag_scoped_key_here"
      }
    }
  }
}
```

---

## Testing & CI

Automated tests (`pytest` + `httpx.AsyncClient`) verify both functional behavior and security invariants—and run automatically via GitHub Actions on every push.

```bash
docker compose exec -e RATE_LIMIT_ENABLED=false -e TEST_DATABASE_URL="postgresql+asyncpg://vaultrag:vaultrag_local_dev_password@db:5432/vaultrag_test" backend pytest -v
```

### What Is Tested
- **RBAC Isolation:** Confirms unauthorized users and scoped MCP keys cannot retrieve chunks from restricted departments.
- **Hybrid Search & RRF:** Validates combined `pgvector` + full-text ranking behavior.
- **Document Ingestion:** PDF/Markdown/TXT parsing, chunking, indexing, and deletion.
- **Grounding & Refusal:** Confirms inline citations on valid hits and strict refusal on out-of-scope queries.
- **Governance:** Monthly budget cap enforcement (`HTTP 429`), live model switch persistence, and immutable audit logging.

---

## Project Structure

```text
vaultrag/
├── backend/              # FastAPI app, SQLAlchemy async models, hybrid RAG, RBAC, LLM adapters, seed docs
├── frontend/             # React + TypeScript + Tailwind editorial UI
├── mcp_server/           # Scoped read-only Model Context Protocol (MCP) server
├── docs/media/           # Demo GIF & architecture diagram
├── .github/workflows/    # Automated pytest + lint CI pipeline
├── docker-compose.yml    # 1-command full-stack setup (PostgreSQL/pgvector, API, UI)
└── .env.example          # Environment configuration template
```

---

## License

MIT License — see [LICENSE](LICENSE) for details.