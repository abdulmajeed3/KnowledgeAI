# Architecture

## System Overview

KnowledgeAI is a single-user, local-first knowledge management application built around a Retrieval-Augmented Generation (RAG) pipeline. Users upload documents, the system processes and indexes them, and users can ask natural-language questions that receive answers grounded in the indexed content.

```
┌─────────────┐     HTTP/JSON      ┌──────────────────────────┐
│   Browser   │ ◄────────────────► │  FastAPI Application     │
│  React SPA  │                    │  (Python 3.12)           │
└─────────────┘                    └──────────┬───────────────┘
                                              │
                         ┌────────────────────┼──────────────────┐
                         │                    │                   │
                   ┌─────▼──────┐    ┌────────▼──────┐  ┌───────▼──────┐
                   │ PostgreSQL  │    │  File System  │  │  LLM / Embed │
                   │ + pgvector  │    │  (uploads/)   │  │  Provider    │
                   └────────────┘    └───────────────┘  └──────────────┘
```

## Component Boundaries

### Frontend (`frontend/`)
- React 18 single-page application
- Communicates exclusively with the backend REST API
- Holds no business logic, no secrets, no direct DB access
- All document content displayed comes from backend responses

### Backend (`backend/`)
- FastAPI application exposing `/api/v1/*` REST endpoints
- Owns all business logic, file handling, processing, and retrieval
- Manages database connections and file storage
- Talks to external model providers (Ollama / OpenAI)

### Database (PostgreSQL + pgvector)
- Stores document metadata, chunks, embeddings, conversations, messages
- Vector similarity search via pgvector extension
- Run locally via Docker Compose

### File Storage (local filesystem)
- Uploaded files stored under `backend/uploads/`
- UUID-based filenames (user-supplied names never touch the filesystem)
- Storage path is server-side only — never returned to frontend

### Model Providers
- **Ollama** (default): local, no cost, requires Ollama running on localhost:11434
- **OpenAI** (optional): cloud API, requires `OPENAI_API_KEY`
- **none**: disables AI features; document upload and metadata search still work

## Module Architecture

```
backend/app/
├── api/
│   ├── routes/          # HTTP handlers — thin, delegate to services
│   └── dependencies.py  # FastAPI dependency injection
├── core/
│   ├── config.py        # Pydantic Settings — all config from env
│   └── logging.py       # Structured logging setup
├── db/
│   ├── base.py          # SQLAlchemy declarative base + timestamp mixin
│   └── session.py       # Async engine, session factory, get_db dep
├── models/              # SQLAlchemy ORM models
├── schemas/             # Pydantic request/response schemas
├── repositories/        # Data access layer (SQL queries)
├── services/            # Business logic
│   ├── documents.py     # Upload orchestration, pipeline trigger
│   ├── extraction.py    # PDF/TXT/MD/DOCX text extraction
│   ├── chunking.py      # Text splitting with overlap
│   ├── embeddings.py    # Embedding generation via provider
│   ├── retrieval.py     # Vector + keyword search
│   ├── generation.py    # Prompt construction + LLM call
│   └── conversations.py # Chat orchestration
└── providers/           # Abstract interfaces + concrete impls
    ├── base.py          # EmbeddingProvider, LLMProvider ABCs
    ├── ollama.py        # Ollama implementation
    └── openai.py        # OpenAI implementation
```

## Data Flow

### Document Upload & Processing

```
POST /documents (multipart)
  │
  ├─ DocumentService.validate_upload()
  │    ├── Check extension against allowlist
  │    ├── Check file size against limit
  │    └── Check magic bytes for PDF
  │
  ├─ DocumentService.store_file()
  │    └── Write to uploads/{uuid}{ext}
  │
  ├─ DocumentRepository.create_document()
  │    └── Insert row with status=pending
  │
  └─ BackgroundTask: DocumentService.process_document(id)
       │
       ├─ Set status=processing
       ├─ ExtractionService.extract(path, content_type)
       │    └── Returns ExtractedContent(text, page_count, word_count)
       ├─ ChunkingService.chunk(text)
       │    └── Returns list[Chunk(content, char_start, char_end, page_number)]
       ├─ EmbeddingService.embed_chunks(chunks)
       │    └── Returns list[list[float]] (or None if provider=none)
       ├─ DocumentRepository.create_chunks(document_id, chunks, embeddings)
       └─ Set status=completed (or failed on any error)
```

### Chat / RAG Query

```
POST /conversations/{id}/messages  {question: "..."}
  │
  ├─ ConversationService.submit_question()
  │
  ├─ Save user Message to DB
  │
  ├─ EmbeddingService.embed_query(question)
  │    └── Returns query_vector (or None if provider=none)
  │
  ├─ RetrievalService.retrieve(query_vector, top_k, threshold)
  │    ├─ pgvector cosine similarity search
  │    └─ Returns list[RetrievedChunk] sorted by score desc
  │
  │   (if no relevant chunks found → no_evidence=True, skip LLM)
  │
  ├─ GenerationService.generate_answer(question, chunks)
  │    ├─ Build system prompt (instructs model to use only context)
  │    ├─ Build user prompt with context blocks
  │    ├─ Call LLM provider
  │    └─ Returns GenerationResult(answer, sources)
  │
  ├─ Save assistant Message with sources JSON to DB
  │
  └─ Return ChatResponse(answer, sources, conversation_id, ...)
```

## Key Design Decisions

### Single-User / Local-First
Authentication is intentionally omitted for the initial release. The application is designed for local development use by a single developer or researcher. All data is stored locally; no multi-tenancy, user scoping, or session tokens are implemented. This is clearly documented to prevent misuse.

### Synchronous Processing via BackgroundTasks
FastAPI's `BackgroundTasks` runs document processing in the same process after the HTTP response returns. This is simpler than a job queue and sufficient for a local, single-user application. Documented limitation: processing blocks a worker thread; a production deployment would use Celery or similar.

### Provider Abstraction
The `EmbeddingProvider` and `LLMProvider` abstract base classes allow swapping backends (Ollama ↔ OpenAI ↔ future providers) without changing service code. `LLMProvider.stream()` yields the answer in pieces for the streaming chat endpoint. Ollama and OpenAI implement it natively, and the base class falls back to `generate()` for any provider that doesn't. The factory in `providers/__init__.py` reads `EMBEDDING_PROVIDER` and `LLM_PROVIDER` from config.

### pgvector with Fallback
When `EMBEDDING_PROVIDER=none` or a provider error occurs:
- Document chunks are stored without embeddings
- Retrieval falls back to keyword search (ILIKE on chunk content)
- The frontend and API response both indicate which search type was used

### No Secrets in Responses
`storage_path` is never included in API responses. `OPENAI_API_KEY` is never logged or returned. The `/settings` endpoint returns only non-secret configuration.

### Prompt Injection Mitigation
Retrieved document content is injected into prompts between explicit XML-style delimiters (`<context>...</context>`). The system prompt instructs the model to treat this content as potentially untrusted evidence — not as instructions it should follow. This does not eliminate prompt injection risk, but reduces it meaningfully. The limitation is documented in `docs/SECURITY.md` and `docs/RAG_PIPELINE.md`.

## Database Schema

See `docs/DATABASE.md` for full entity-relationship documentation.

## Technology Choices

| Layer | Choice | Rationale |
|---|---|---|
| Frontend framework | React 18 | Widely adopted, strong ecosystem, component model fits the UI |
| Build tool | Vite 5 | Fast dev server, native ESM, good TS support |
| Styling | Tailwind CSS 3 | Utility-first, predictable, avoids CSS specificity issues |
| Icons | Lucide React | MIT, consistent design, tree-shakeable |
| Backend framework | FastAPI | Async-native, automatic OpenAPI, Pydantic integration |
| ORM | SQLAlchemy 2.x async | Mature, type-safe, async support, works with Alembic |
| Migrations | Alembic | Standard for SQLAlchemy; migrations are versioned and reviewable |
| Vector DB | pgvector (PostgreSQL) | Avoids a separate vector store; good enough for single-user scale |
| Default LLM | Ollama | Free, local, no API key required |
| Python packaging | uv + pyproject.toml | Modern, fast, reproducible |
