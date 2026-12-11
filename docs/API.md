# API Reference

The backend exposes a versioned REST API at `/api/v1`. Full interactive documentation (Swagger UI) is available at http://localhost:8000/docs when the backend is running.

## Base URL

```
http://localhost:8000/api/v1
```

## Response Format

All responses use JSON. Errors follow a consistent shape:

```json
{"detail": "Human-readable error message"}
```

Validation errors (422) include field-level detail:
```json
{
  "detail": [
    {"loc": ["body", "question"], "msg": "String too long", "type": "string_too_long"}
  ]
}
```

## Endpoints

---

### Health

#### `GET /health`

Returns application health including database connectivity and provider status.

**Response 200:**
```json
{
  "status": "ok",
  "database": "connected",
  "embedding_provider": {
    "provider": "ollama",
    "available": true,
    "model": "nomic-embed-text",
    "error": null
  },
  "llm_provider": {
    "provider": "ollama",
    "available": true,
    "model": "llama3.2",
    "error": null
  }
}
```

#### `GET /readiness`

Returns `200 OK` if the database is reachable, `503 Service Unavailable` otherwise. Used by load balancers and container health checks.

---

### Documents

#### `POST /documents`

Upload a document for processing.

**Content-Type:** `multipart/form-data`

**Body:**
- `file`: binary file (PDF, TXT, MD, DOCX)

**Response 201:**
```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "original_filename": "my-document.pdf",
  "content_type": "application/pdf",
  "file_size": 204800,
  "status": "pending",
  "error_message": null,
  "page_count": null,
  "word_count": null,
  "processed_at": null,
  "chunk_count": 0,
  "created_at": "2024-11-15T10:30:00Z",
  "updated_at": "2024-11-15T10:30:00Z"
}
```

**Errors:**
- `422` — unsupported file type, file too large, or validation failure
- `400` — file is empty

---

#### `GET /documents`

List documents with pagination and optional search.

**Query params:**
- `page` (int, default 1)
- `page_size` (int, default 20, max 100)
- `search` (string, optional) — filter by filename

**Response 200:**
```json
{
  "items": [...],
  "total": 42,
  "page": 1,
  "page_size": 20,
  "pages": 3
}
```

---

#### `GET /documents/{id}`

Get a single document's details.

**Response 200:** Document object (same shape as upload response)

**Errors:** `404` if not found

---

#### `DELETE /documents/{id}`

Delete a document and all its chunks.

**Response 204** (no body)

**Errors:** `404` if not found

---

#### `POST /documents/{id}/retry`

Retry processing a failed document.

**Response 200:** Updated Document object with status reset to `pending`

**Errors:**
- `404` if not found
- `422` if document is not in `failed` status

---

#### `GET /documents/{id}/chunks`

List the text chunks for a processed document. Useful for debugging.

**Query params:** `page`, `page_size`

**Response 200:**
```json
{
  "items": [
    {
      "id": "...",
      "chunk_index": 0,
      "content": "First 512 characters of extracted text...",
      "page_number": 1,
      "has_embedding": true
    }
  ],
  "total": 15,
  "page": 1,
  "page_size": 20,
  "pages": 1
}
```

---

### Conversations

#### `POST /conversations`

Create a new conversation.

**Body (optional):**
```json
{"title": "My question about authentication"}
```

**Response 201:**
```json
{
  "id": "...",
  "title": "New Conversation",
  "created_at": "...",
  "updated_at": "..."
}
```

---

#### `GET /conversations`

List conversations, most recently updated first.

**Query params:** `page`, `page_size`

**Response 200:** Paginated list of Conversation objects

---

#### `GET /conversations/{id}`

Get a conversation with its message history.

**Response 200:**
```json
{
  "id": "...",
  "title": "...",
  "created_at": "...",
  "updated_at": "...",
  "messages": [
    {
      "id": "...",
      "conversation_id": "...",
      "role": "user",
      "content": "What does the document say about authentication?",
      "sources": null,
      "created_at": "..."
    },
    {
      "id": "...",
      "conversation_id": "...",
      "role": "assistant",
      "content": "According to the documentation...",
      "sources": [
        {
          "document_id": "...",
          "document_name": "architecture.pdf",
          "excerpt": "Authentication uses JWT tokens...",
          "page_number": 3,
          "chunk_index": 12,
          "relevance_score": 0.87
        }
      ],
      "created_at": "..."
    }
  ]
}
```

---

#### `PATCH /conversations/{id}`

Rename a conversation.

**Body:**
```json
{"title": "New title"}
```

**Response 200:** Updated Conversation object

---

#### `DELETE /conversations/{id}`

Delete a conversation and all its messages.

**Response 204** (no body)

---

#### `POST /conversations/{id}/messages`

Submit a question and receive an AI-generated answer.

**Body:**
```json
{"question": "What does the document say about authentication?"}
```

**Response 200:**
```json
{
  "answer": "According to the uploaded documentation...",
  "sources": [
    {
      "document_id": "...",
      "document_name": "architecture.pdf",
      "excerpt": "Authentication uses JWT tokens with 24-hour expiry...",
      "page_number": 3,
      "chunk_index": 12,
      "relevance_score": 0.87
    }
  ],
  "conversation_id": "...",
  "message_id": "...",
  "no_evidence": false
}
```

When no relevant document chunks are found:
```json
{
  "answer": "The knowledge base does not contain enough information to answer this question reliably.",
  "sources": [],
  "conversation_id": "...",
  "message_id": "...",
  "no_evidence": true
}
```

**Errors:**
- `422` — question too long or empty
- `503` — LLM provider unavailable (returns error detail, not a fabricated answer)

---

#### `POST /conversations/{id}/messages/stream`

Submit a question and receive the answer token by token as
[Server-Sent Events](https://html.spec.whatwg.org/multipage/server-sent-events.html).
This is what the chat UI uses. The body is the same as for the non-streaming endpoint.

Validation happens before the stream opens, so a bad request still gets a normal HTTP
error (`404` unknown conversation, `422` question too long or empty). Once the stream is
open (`200`, `Content-Type: text/event-stream`), the question is saved and these events
follow, in order:

| Event | When | `data` |
|-------|------|--------|
| `sources` | Once, after retrieval | `{"sources": [SourceCitation, ...]}` (empty when there is no evidence) |
| `token` | Zero or more times | `{"content": "next piece of the answer"}` |
| `done` | Once, after the answer is saved | Same shape as the non-streaming response, including `message_id` |
| `error` | Instead of `done`, on an unexpected failure | `{"detail": "..."}` |

```
event: sources
data: {"sources": [{"document_name": "architecture.pdf", "page_number": 3, ...}]}

event: token
data: {"content": "According to "}

event: token
data: {"content": "the uploaded documentation..."}

event: done
data: {"answer": "According to the uploaded documentation...", "message_id": "...", ...}
```

No-evidence and provider-unavailable answers arrive the same way, as a single `token`
followed by `done` with `no_evidence` or `provider_unavailable` set. If the model fails
partway through, the text so far is kept and a note saying the answer was interrupted
is streamed and saved.

**Stopping early.** If the client disconnects (for example, the Stop button in the UI),
the server stops the model and saves the text produced so far, followed by
`[Stopped before the answer was complete.]`, so the conversation history matches what
the user saw.

Try it with curl (`-N` disables output buffering):

```bash
curl -N -X POST http://localhost:8000/api/v1/conversations/$ID/messages/stream \
  -H 'Content-Type: application/json' \
  -d '{"question": "What does the document say about authentication?"}'
```

> Browsers' `EventSource` only supports GET, so the frontend reads this POST response with
> `fetch` and a stream reader (see `streamChat` in `frontend/src/services/api.ts`).
> Behind a reverse proxy, turn response buffering off for this path. The endpoint sends
> `X-Accel-Buffering: no` for nginx.

---

### Search

#### `POST /search`

Search document chunks semantically or by keyword.

**Body:**
```json
{
  "query": "authentication JWT tokens",
  "limit": 10
}
```

**Response 200:**
```json
{
  "results": [
    {
      "document_id": "...",
      "document_name": "architecture.pdf",
      "excerpt": "Authentication uses JWT tokens with 24-hour expiry...",
      "page_number": 3,
      "chunk_index": 12,
      "score": 0.89
    }
  ],
  "query": "authentication JWT tokens",
  "search_type": "semantic"
}
```

`search_type` is `"semantic"` when vector search was used, `"keyword"` when embeddings were unavailable.

---

### Settings

#### `GET /settings`

Returns non-secret application configuration and provider status.

**Response 200:**
```json
{
  "chunk_size": 512,
  "chunk_overlap": 64,
  "retrieval_top_k": 5,
  "retrieval_score_threshold": 0.3,
  "max_upload_size_mb": 50,
  "allowed_extensions": ["pdf", "txt", "md", "docx"],
  "embedding_provider": "ollama",
  "llm_provider": "ollama",
  "embedding_status": {
    "provider": "ollama",
    "available": true,
    "model": "nomic-embed-text",
    "error": null
  },
  "llm_status": {
    "provider": "ollama",
    "available": true,
    "model": "llama3.2",
    "error": null
  }
}
```

#### `GET /stats`

Returns aggregate statistics for the dashboard.

**Response 200:**
```json
{
  "total_documents": 12,
  "completed_documents": 10,
  "pending_documents": 1,
  "failed_documents": 1,
  "processing_documents": 0,
  "total_conversations": 5
}
```
