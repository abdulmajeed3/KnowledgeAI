# KnowledgeAI

> **Reference Only — All Rights Reserved**
>
> This repository is publicly available for portfolio presentation and technical evaluation only. Public visibility does not grant permission to deploy, operate, commercially use, modify, redistribute, or create derivative works from this software. Any additional use requires prior written authorization under the applicable license and subject to applicable law. All rights not expressly granted are reserved.
>
> See [LICENSE](LICENSE). To request permission for additional use, contact majeed.developer0@gmail.com.

A private, source-grounded knowledge assistant. Upload your documents, ask natural-language questions, and receive answers backed by direct citations to your content.

KnowledgeAI implements a complete Retrieval-Augmented Generation (RAG) pipeline: documents are extracted, chunked, embedded, and stored as vectors — so every answer traces back to specific passages in your knowledge base, not to the model's general training data.

---

## Features

- **Document Management** — Upload PDF, Word, Markdown, and plain-text files; track processing status; delete with confirmation
- **Real RAG Pipeline** — Text extraction → chunking → embeddings → pgvector similarity search → LLM generation with citations
- **Source Citations** — Every answer includes the document name, excerpt, page number, and relevance score for each supporting passage
- **Honest No-Evidence Responses** — When the knowledge base lacks relevant content, the application says so clearly rather than fabricating an answer
- **Streaming Answers** — Answers appear token by token over Server-Sent Events, with citations shown as soon as retrieval finishes and a Stop button to cut an answer short
- **Conversation History** — Persistent, nameable conversations with full message history
- **Semantic Search** — Search document chunks by meaning, not just keywords
- **Provider Flexibility** — Ollama (local, free) or OpenAI; embeddings and LLM configured independently
- **No-AI Fallback** — Document management and keyword search work without any model provider
- **Polished Frontend** — Modern React SPA with dashboard, document library, chat workspace, search, and settings

---

## Architecture

```mermaid
graph LR
    Browser["React SPA<br/>(Vite + TypeScript)"]
    API["FastAPI Backend<br/>(Python 3.12)"]
    DB["PostgreSQL 16<br/>+ pgvector"]
    FS["File System<br/>(uploads/)"]
    Provider["Model Provider<br/>(Ollama / OpenAI)"]

    Browser -->|HTTP/JSON| API
    API -->|SQLAlchemy async| DB
    API -->|aiofiles| FS
    API -->|httpx| Provider
```

### Module Structure

```
backend/app/
├── api/routes/          # HTTP handlers (thin layer)
├── services/            # Business logic
│   ├── extraction.py    # PDF/DOCX/TXT/MD text extraction
│   ├── chunking.py      # Paragraph-aware text splitting
│   ├── embeddings.py    # Batch embedding via provider
│   ├── retrieval.py     # Vector + keyword search
│   ├── generation.py    # Prompt construction + LLM call
│   └── documents.py     # Pipeline orchestration
├── providers/           # Ollama and OpenAI implementations
├── repositories/        # Data access layer
├── models/              # SQLAlchemy ORM models
└── schemas/             # Pydantic request/response schemas

frontend/src/
├── features/            # Dashboard, Documents, Chat, Search, Settings
├── components/          # Reusable UI components
├── services/api.ts      # Typed API client
└── types/index.ts       # TypeScript type definitions
```

---

## RAG Pipeline

```mermaid
flowchart TD
    Upload["Upload Document"] --> Validate["1. Validate\n(extension, size, magic bytes)"]
    Validate --> Store["2. Store\n(UUID filename)"]
    Store --> Extract["3. Extract Text\n(pypdf / python-docx / plain text)"]
    Extract --> Chunk["4. Chunk\n(paragraph-aware, configurable overlap)"]
    Chunk --> Embed["5. Embed\n(Ollama nomic-embed-text / OpenAI)"]
    Embed --> Index["6. Index\n(pgvector HNSW, cosine similarity)"]

    Query["User Question"] --> EmbedQ["7. Embed Query\n(same model)"]
    EmbedQ --> Retrieve["8. Retrieve\n(cosine similarity, top-K, threshold)"]
    Retrieve --> |"chunks found"| Build["9. Build Prompt\n(evidence + question)"]
    Retrieve --> |"no evidence"| NoEvidence["Return: no evidence found"]
    Build --> Generate["10. Generate Answer\n(LLM with context boundary)"]
    Generate --> Cite["11. Return Answer + Citations\n(document, excerpt, page, score)"]
```

See [docs/RAG_PIPELINE.md](docs/RAG_PIPELINE.md) for implementation details, configuration, and limitations.

---

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Frontend | React 18, TypeScript 5 (strict), Vite 5, Tailwind CSS 3 |
| Icons | Lucide React |
| Backend | Python 3.12, FastAPI, Pydantic v2 |
| ORM / Migrations | SQLAlchemy 2.x async, Alembic |
| Database | PostgreSQL 16 + pgvector |
| Embedding (local) | Ollama + nomic-embed-text (768 dims) |
| LLM (local) | Ollama + llama3.2 |
| Embedding (cloud) | OpenAI text-embedding-3-small (optional) |
| LLM (cloud) | OpenAI GPT-4o-mini (optional) |
| Backend testing | pytest, pytest-asyncio, HTTPX |
| Frontend testing | Vitest, React Testing Library, MSW v2 |
| Python packaging | uv + pyproject.toml |
| CI | GitHub Actions |

---

## Prerequisites

| Tool | Version | Notes |
|------|---------|-------|
| Python | 3.12+ | Backend |
| Node.js | 20+ | Frontend |
| Docker | 24+ | PostgreSQL |
| Docker Compose | v2 | `docker compose` (not `docker-compose`) |
| uv | 0.5+ | Python package manager |
| Ollama | latest | Optional; for local AI features |

---

## Quick Start

### 1. Clone and configure

```bash
git clone https://github.com/your-username/KnowledgeAI.git
cd KnowledgeAI
cp .env.example .env
# Edit .env — defaults work for standard local setup
```

Generate a secret key:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
# Paste output into APP_SECRET_KEY in .env
```

### 2. Start PostgreSQL

```bash
docker compose up -d postgres
# Wait for health check: docker compose ps
```

### 3. Set up and start the backend

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

Verify: http://localhost:8000/api/v1/health

### 4. Set up and start the frontend

```bash
# In a new terminal
cd frontend
npm install
npm run dev
```

Open: http://localhost:5173

### 5. (Optional) Set up Ollama for AI features

```bash
# Install Ollama from https://ollama.ai
ollama pull nomic-embed-text   # embedding model
ollama pull llama3.2           # LLM for answer generation
```

Without Ollama, document upload and keyword search work — but chat returns a "no LLM configured" message.

---

## Configuration

All configuration is via environment variables (copy `.env.example` to `.env`).

| Variable | Default | Description |
|----------|---------|-------------|
| `POSTGRES_*` | see .env.example | Database connection |
| `APP_SECRET_KEY` | — | Required; generate a random 32+ char string |
| `EMBEDDING_PROVIDER` | `ollama` | `ollama` \| `openai` \| `none` |
| `LLM_PROVIDER` | `ollama` | `ollama` \| `openai` \| `none` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API URL |
| `OPENAI_API_KEY` | — | Required only when provider=openai |
| `CHUNK_SIZE` | `512` | Target chunk size (chars / 4 ≈ tokens) |
| `CHUNK_OVERLAP` | `64` | Overlap between adjacent chunks |
| `RETRIEVAL_TOP_K` | `5` | Max chunks retrieved per query |
| `RETRIEVAL_SCORE_THRESHOLD` | `0.3` | Min cosine similarity score (0–1) |
| `MAX_UPLOAD_SIZE_MB` | `50` | Maximum file size |

Full reference: [`.env.example`](.env.example)

---

## Workflow

### Upload a document

1. Click **Upload Document** on the dashboard or documents page
2. Drag a file or click to browse — accepts `.pdf`, `.txt`, `.md`, `.docx`
3. The document appears with status **Pending**, then **Processing**, then **Completed**
4. Processing generates text chunks and (if enabled) vector embeddings

### Ask a question

1. Click **New Chat** from the dashboard or the Chat page
2. Type a question in the composer and press **Enter** or click **Send**
3. The answer appears with expandable **Source** cards showing the relevant passages
4. If the knowledge base has no relevant content, you'll see a clear "no evidence" message

### Search semantically

1. Open the **Search** page
2. Type a query and press **Enter**
3. Results show matching passages from your documents with relevance scores

---

## Repository Structure

```
KnowledgeAI/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # HTTP handlers
│   │   ├── core/             # Config, logging
│   │   ├── db/               # Database session
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic schemas
│   │   ├── repositories/     # Data access
│   │   ├── services/         # Business logic + RAG pipeline
│   │   ├── providers/        # Ollama, OpenAI implementations
│   │   └── main.py           # FastAPI app factory
│   ├── alembic/              # Database migrations
│   ├── tests/                # pytest test suite
│   └── pyproject.toml
├── frontend/
│   ├── src/
│   │   ├── app/              # Router, App root
│   │   ├── components/       # Reusable UI (Button, Card, Dialog, ...)
│   │   ├── features/         # Dashboard, Documents, Chat, Search, Settings
│   │   ├── services/api.ts   # Typed API client
│   │   └── types/            # TypeScript types
│   ├── package.json
│   └── vite.config.ts
├── docs/                     # Architecture, API, database, security, ...
├── .github/workflows/        # GitHub Actions CI
├── docker-compose.yml        # Local PostgreSQL + pgvector
├── .env.example              # Config template (no secrets)
└── README.md
```

---

## Development Commands

### Backend

```bash
cd backend

uv sync                          # Install dependencies
uv run uvicorn app.main:app --reload  # Start dev server
uv run alembic upgrade head      # Apply migrations
uv run pytest tests/ -v          # Run tests
uv run ruff check .              # Lint
uv run ruff format .             # Format
uv run mypy app/                 # Type check
```

### Frontend

```bash
cd frontend

npm install                      # Install dependencies
npm run dev                      # Start dev server
npm test                         # Run tests
npm run typecheck                # TypeScript check
npm run lint                     # ESLint
npm run build                    # Production build
```

---

## API Documentation

Interactive Swagger UI: http://localhost:8000/docs (requires backend running)

ReDoc: http://localhost:8000/redoc

Endpoint overview: [docs/API.md](docs/API.md)

---

## Documentation

| Document | Contents |
|----------|----------|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | System design, modules, data flow, technology decisions |
| [docs/RAG_PIPELINE.md](docs/RAG_PIPELINE.md) | Extraction, chunking, embedding, retrieval, generation, limitations |
| [docs/DATABASE.md](docs/DATABASE.md) | Schema, indexes, migrations, backup |
| [docs/SECURITY.md](docs/SECURITY.md) | File validation, secrets, prompt injection, known risks |
| [docs/API.md](docs/API.md) | Endpoint reference with request/response examples |
| [docs/SETUP.md](docs/SETUP.md) | Complete local setup instructions |
| [docs/TESTING.md](docs/TESTING.md) | Test setup, commands, coverage |
| [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) | Conventions, adding features, migrations |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Common errors and fixes |

---

## Known Limitations

- **Single-user only**: no authentication or multi-tenancy — local development use only
- **Scanned PDFs**: OCR is not implemented; image-only PDFs cannot be processed
- **Synchronous processing**: large files may take 30–60 seconds; no background job queue
- **Prompt injection**: partial mitigation only; do not use with adversarial content
- **Embedding model consistency**: changing the embedding model requires reprocessing all documents
- **Local file storage only**: no S3 or cloud storage backend

---

## Roadmap

- [ ] Authentication and multi-user support
- [x] Streaming LLM responses
- [ ] OCR for scanned PDFs
- [ ] Background job queue (Celery) for large documents
- [ ] Document versioning / re-upload
- [ ] Conversation export (PDF, Markdown)
- [ ] S3-compatible file storage
- [ ] Web URL ingestion
- [ ] Document collections / tagging

---

## Screenshots

> Screenshots will be added once the application is running. To add your own:
> 1. Run the application locally following the Quick Start above
> 2. Take screenshots of each main screen
> 3. Place them in `docs/screenshots/` and reference them here

---

## Security and Privacy

- All data is stored locally on your machine (database + uploaded files)
- Model providers: Ollama processes everything locally; OpenAI sends text to their API
- No telemetry, analytics, or external data collection by KnowledgeAI itself
- See [docs/SECURITY.md](docs/SECURITY.md) for the full security model

**This application is not designed for shared or internet-facing deployments.** Do not expose it on a network without first implementing authentication.

---

## License

Copyright (c) 2026 Abdul Majeed. All rights reserved.

This project is published under a custom **Reference-Only Source-Available License**. It is **not** an open-source license. See [LICENSE](LICENSE). Deployment, commercial use, modification and redistribution require prior written authorization. Permission requests: majeed.developer0@gmail.com

---

## What Is Actually Implemented

This section documents what has been built and tested, without exaggeration:

**Implemented:**
- Complete FastAPI backend with full RAG pipeline (extraction, chunking, embeddings, vector retrieval, generation, citations)
- Ollama and OpenAI provider integrations
- PostgreSQL schema with pgvector and Alembic migrations
- React/TypeScript frontend with all major screens (dashboard, documents, chat, search, settings)
- Conversation persistence with source citations stored in the database
- No-evidence detection (honest fallback, LLM not called when no relevant chunks found)
- Document processing pipeline with status tracking and retry
- Semantic search with keyword fallback
- pytest backend test suite with mocked providers
- Vitest frontend test suite with MSW API mocks
- GitHub Actions CI for both suites
- Comprehensive documentation

**Not implemented in this release:**
- Authentication / multi-user support
- OCR for scanned PDFs
- Production deployment configuration
- End-to-end browser tests (Playwright/Cypress)
- Document search by content (only chunk-level search is implemented)
