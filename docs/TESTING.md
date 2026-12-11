# Testing

## Overview

KnowledgeAI has two test suites: a Python backend suite (pytest) and a TypeScript frontend suite (Vitest + React Testing Library).

## Backend Tests

### Setup

```bash
cd backend

# Install dev dependencies (included in uv sync)
uv sync

# Environment for tests (use separate DB or mock providers)
export APP_ENV=test
export EMBEDDING_PROVIDER=none
export LLM_PROVIDER=none
export POSTGRES_DB=knowledgeai_test
```

Tests that need the database use a dedicated test database (`knowledgeai_test`). They do NOT run against your development database.

### Running Tests

```bash
cd backend

# Run all tests
uv run pytest tests/ -v

# Run with coverage
uv run pytest tests/ --cov=app --cov-report=term-missing

# Run a specific test file
uv run pytest tests/test_health.py -v

# Run tests matching a pattern
uv run pytest tests/ -k "upload" -v
```

### Test Database Setup

If using a real PostgreSQL test database:

```bash
# Create test database
psql -U knowledgeai -c "CREATE DATABASE knowledgeai_test;"

# Run migrations against test DB
POSTGRES_DB=knowledgeai_test uv run alembic upgrade head
```

Alternatively, the test fixtures can use SQLite with aiosqlite for unit tests that don't require pgvector. Tests that specifically test vector search are marked `@pytest.mark.requires_pgvector` and skipped in SQLite mode.

### Test Structure

```
tests/
├── conftest.py              # Fixtures: client, db, mock providers
├── test_health.py           # Health and readiness endpoints
├── test_documents.py        # Upload, validation, metadata, deletion
├── test_conversations.py    # Create, message, rename, delete
└── test_rag.py              # Chunking, embeddings, retrieval, generation
```

### Key Fixtures

**`async_client`** — HTTPX async test client pointing at the test FastAPI app.

**`db_session`** — Async SQLAlchemy session backed by the test database. Each test function gets a fresh transaction that rolls back after the test.

**`mock_embedding_provider`** — Returns deterministic fake embeddings (all zeros with a small random component). Never calls Ollama or OpenAI.

**`mock_llm_provider`** — Returns a canned answer string. Never calls any LLM.

**`sample_pdf`** / **`sample_txt`** / **`sample_docx`** — Small in-memory test files used for upload tests.

### What Is Tested

| Area | Tests |
|------|-------|
| Health | GET /health returns 200; DB status; provider status |
| Documents | Upload valid PDF/TXT/MD/DOCX; reject unsupported extension; reject oversized file; reject bad magic bytes; list pagination; document detail; delete with cascade; processing status transitions; retry failed doc |
| Extraction | PDF text extraction; DOCX paragraph extraction; TXT with UTF-8; empty PDF returns failure |
| Chunking | Basic split; paragraph boundary; overlap size; minimum chunk length; empty text |
| Conversations | Create; submit question with mocked retrieval+generation; no-evidence behavior; message history; rename; delete |
| RAG | Embedding batch; retrieval with threshold; keyword fallback; prompt construction; source citation building; provider unavailable |
| API | 422 on invalid input; 404 on missing resource; 400 on business rule violations |

### External Dependencies

All tests mock external model providers. Core logic tests do not require:
- Ollama running
- OpenAI API key
- Network access

## Frontend Tests

### Setup

```bash
cd frontend
npm install
```

### Running Tests

```bash
cd frontend

# Run all tests once
npm test

# Watch mode (re-runs on file change)
npm run test:watch

# With coverage
npm run test:coverage
```

### Test Structure

```
src/
├── test/
│   ├── setup.ts              # Vitest setup, jest-dom matchers
│   └── mocks/
│       └── handlers.ts       # MSW v2 API mock handlers
└── features/
    ├── dashboard/__tests__/
    │   └── DashboardPage.test.tsx
    ├── documents/__tests__/
    │   └── DocumentsPage.test.tsx
    ├── chat/__tests__/
    │   └── ChatPage.test.tsx
    └── search/__tests__/
        └── SearchPage.test.tsx
```

### What Is Tested

| Area | Tests |
|------|-------|
| Dashboard | Stats cards render; loading skeletons; empty state; navigation links |
| Documents | Document list renders; empty state; upload dialog opens; file type validation error |
| Chat | Empty state for new conversation; submit shows loading; answer with sources displayed; no-evidence message |
| Search | Search form submits; results display; empty results state |

### MSW Handlers

All API calls are intercepted by Mock Service Worker (MSW) in tests. Handlers in `src/test/mocks/handlers.ts` return realistic mock data matching the backend schemas. Tests do not make real HTTP requests.

## CI Integration

GitHub Actions runs both test suites on every push and pull request:

- **Backend CI** (`.github/workflows/backend.yml`): spins up a PostgreSQL + pgvector service container, runs migrations, then runs pytest
- **Frontend CI** (`.github/workflows/frontend.yml`): runs typecheck, lint, tests, and production build

See `.github/workflows/` for the complete configuration.

## Coverage Targets

These are guidelines, not hard gates:

| Suite | Target |
|-------|--------|
| Backend (lines) | ≥ 80% |
| Frontend (statements) | ≥ 70% |

Coverage is reported but does not currently fail the CI build. Critical paths (upload validation, RAG pipeline, conversation persistence) are prioritized.
