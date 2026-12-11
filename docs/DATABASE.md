# Database

## Overview

KnowledgeAI uses **PostgreSQL 16** with the **pgvector** extension for storing document metadata, chunks, vector embeddings, conversations, and messages.

## Prerequisites

- PostgreSQL 16+
- pgvector extension: `CREATE EXTENSION IF NOT EXISTS vector;`

The Docker Compose setup handles pgvector installation automatically via the `pgvector/pgvector:pg16` image.

## Schema

### Entity-Relationship Diagram

```
documents 1──────────────────────── * document_chunks
    │ id (PK, UUID)                      │ id (PK, UUID)
    │ filename                           │ document_id (FK)
    │ original_filename                  │ chunk_index
    │ content_type                       │ content (TEXT)
    │ file_size                          │ embedding (vector(N))
    │ storage_path                       │ page_number
    │ status (enum)                      │ char_start
    │ error_message                      │ char_end
    │ page_count                         │ created_at
    │ word_count                         └ updated_at
    │ processed_at
    │ chunk_count
    │ created_at
    └ updated_at

conversations 1─────────────────────── * messages
    │ id (PK, UUID)                         │ id (PK, UUID)
    │ title                                 │ conversation_id (FK)
    │ created_at                            │ role (enum: user/assistant)
    └ updated_at                            │ content (TEXT)
                                            │ sources (JSONB, nullable)
                                            │ created_at
                                            └ updated_at
```

### Table: `documents`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK, NOT NULL | Server-generated identifier |
| filename | VARCHAR(255) | NOT NULL, UNIQUE | Safe UUID-based storage name |
| original_filename | VARCHAR(500) | NOT NULL | User-provided display name |
| content_type | VARCHAR(100) | NOT NULL | MIME type from upload |
| file_size | BIGINT | NOT NULL | File size in bytes |
| storage_path | TEXT | NOT NULL | Absolute server-side path (never in API response) |
| status | document_status | NOT NULL, DEFAULT 'pending' | Processing state |
| error_message | TEXT | nullable | Human-readable error if status=failed |
| page_count | INTEGER | nullable | Available for PDF; NULL for other formats |
| word_count | INTEGER | nullable | Approximate word count from extracted text |
| processed_at | TIMESTAMPTZ | nullable | When processing completed |
| chunk_count | INTEGER | NOT NULL, DEFAULT 0 | Updated after processing |
| created_at | TIMESTAMPTZ | NOT NULL | Auto-set on insert |
| updated_at | TIMESTAMPTZ | NOT NULL | Auto-updated on any change |

**Indexes:**
- `idx_documents_status` on `status`
- `idx_documents_created_at` on `created_at DESC`

**Enum: `document_status`**
```sql
CREATE TYPE document_status AS ENUM ('pending', 'processing', 'completed', 'failed');
```

### Table: `document_chunks`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK, NOT NULL | Server-generated identifier |
| document_id | UUID | FK → documents.id ON DELETE CASCADE | Parent document |
| chunk_index | INTEGER | NOT NULL | Position within document (0-based) |
| content | TEXT | NOT NULL | Raw chunk text (for retrieval and display) |
| embedding | vector(768) | nullable | Embedding vector; NULL if provider=none |
| page_number | INTEGER | nullable | Best-effort page from char offset; NULL for DOCX/TXT |
| char_start | INTEGER | nullable | Character offset in extracted text |
| char_end | INTEGER | nullable | Character offset in extracted text |
| created_at | TIMESTAMPTZ | NOT NULL | Auto-set on insert |
| updated_at | TIMESTAMPTZ | NOT NULL | Auto-updated on any change |

**Constraints:**
- `UNIQUE (document_id, chunk_index)` — prevents duplicate chunks on reprocess

**Indexes:**
- `idx_chunks_document_id` on `document_id`
- `idx_chunks_embedding_hnsw` on `embedding vector_cosine_ops` using HNSW
  - `m=16, ef_construction=64` (reasonable defaults for local scale)
  - Created only when `embedding IS NOT NULL` exists

**Notes:**
- `embedding` dimension (768) must match `EMBEDDING_DIMENSIONS` config
- Changing embedding models requires dropping and recreating this column plus the index, and reprocessing all documents

### Table: `conversations`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK, NOT NULL | Server-generated identifier |
| title | VARCHAR(200) | NOT NULL | User-set or auto-generated from first question |
| created_at | TIMESTAMPTZ | NOT NULL | Auto-set on insert |
| updated_at | TIMESTAMPTZ | NOT NULL | Auto-updated on any change |

**Indexes:**
- `idx_conversations_updated_at` on `updated_at DESC` (for recent conversations list)

### Table: `messages`

| Column | Type | Constraints | Description |
|--------|------|-------------|-------------|
| id | UUID | PK, NOT NULL | Server-generated identifier |
| conversation_id | UUID | FK → conversations.id ON DELETE CASCADE | Parent conversation |
| role | message_role | NOT NULL | 'user' or 'assistant' |
| content | TEXT | NOT NULL | Message text |
| sources | JSONB | nullable | List of SourceCitation objects for assistant messages |
| created_at | TIMESTAMPTZ | NOT NULL | Auto-set on insert |
| updated_at | TIMESTAMPTZ | NOT NULL | Auto-updated on any change |

**Enum: `message_role`**
```sql
CREATE TYPE message_role AS ENUM ('user', 'assistant');
```

**Indexes:**
- `idx_messages_conversation_id` on `conversation_id`
- `idx_messages_created_at` on `created_at`

**`sources` JSONB structure** (per element):
```json
{
  "document_id": "uuid",
  "document_name": "filename.pdf",
  "excerpt": "first 300 chars of chunk...",
  "page_number": 3,
  "chunk_index": 12,
  "relevance_score": 0.87
}
```

## Migrations

All schema changes are managed by **Alembic**. Never apply manual SQL changes to a database managed by Alembic.

```bash
# Apply all pending migrations
cd backend && alembic upgrade head

# Create a new migration after changing a model
cd backend && alembic revision --autogenerate -m "describe_the_change"

# Check current revision
cd backend && alembic current

# Downgrade one step
cd backend && alembic downgrade -1

# View migration history
cd backend && alembic history
```

### Migration Files

| File | Description |
|------|-------------|
| `0001_initial_schema.py` | Creates all tables, enums, indexes, and pgvector extension |

## Performance Notes

### Vector Search
The HNSW index provides approximate nearest-neighbor search with good recall and query speed. For the expected local scale (thousands to tens of thousands of chunks), this is more than sufficient.

For very large collections (millions of chunks), consider:
- IVFFlat index with a tuned `lists` parameter
- Partitioning by document or date
- Dedicated vector databases (Weaviate, Qdrant, Pinecone)

### Connection Pooling
SQLAlchemy's async engine uses a connection pool (default: pool_size=5, max_overflow=10). These are suitable for a single-user local application.

## Backup and Restore

```bash
# Backup
pg_dump -h localhost -U knowledgeai -d knowledgeai -F c -f knowledgeai_backup.dump

# Restore
pg_restore -h localhost -U knowledgeai -d knowledgeai knowledgeai_backup.dump

# Export uploaded files alongside the DB backup
cp -r backend/uploads/ knowledgeai_uploads_backup/
```

## Resetting the Database

```bash
# Drop and recreate (development only — destroys all data)
cd backend
alembic downgrade base
alembic upgrade head

# Or via psql
psql -U knowledgeai -c "DROP DATABASE knowledgeai;"
psql -U knowledgeai -c "CREATE DATABASE knowledgeai;"
cd backend && alembic upgrade head
```
