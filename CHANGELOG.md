# Changelog

All notable changes to KnowledgeAI are documented here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- Streaming chat answers: `POST /api/v1/conversations/{id}/messages/stream` sends the
  answer as Server-Sent Events (`sources`, `token`, `done`, `error`). Native streaming
  for Ollama and OpenAI; other providers fall back to sending the whole answer at once.
- Chat UI renders answers as they arrive and shows citations before the text is complete.
- Stop button in the chat composer. The server stops the model and saves the partial
  answer, marked as stopped, so history matches what was shown.

### Fixed
- Frontend test setup: MSW handlers now match the relative `/api/v1` base URL the client
  uses, and jsdom gets a `scrollIntoView` stub. This fixed 9 previously failing tests.
- Frontend `tsc` build: added `src/vite-env.d.ts` so `import.meta.env` type-checks.

## [0.1.0] — 2024-11-15

### Added
- Initial release of KnowledgeAI
- Document upload and management (PDF, TXT, Markdown, DOCX)
- Full RAG pipeline: extraction → chunking → embedding → vector retrieval → generation
- Ollama integration for local embeddings (nomic-embed-text) and LLM (llama3.2)
- OpenAI integration as optional alternative provider
- pgvector-based semantic search with cosine similarity
- Keyword search fallback when embeddings are unavailable
- Conversation management with persistent message history
- Source citations in AI answers with document name, excerpt, and page number
- No-evidence detection: honest response when knowledge base lacks relevant content
- React/TypeScript frontend with dashboard, documents, chat, search, and settings pages
- PostgreSQL schema managed by Alembic migrations
- Automated CI via GitHub Actions (backend + frontend)
- Comprehensive documentation (README, architecture, RAG pipeline, security, API, database, setup, testing, development)
