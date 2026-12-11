# Troubleshooting

## PostgreSQL / Docker

### `docker compose up` fails — port 5432 already in use

Another PostgreSQL instance is running on your machine.

```bash
# Find what's using port 5432
lsof -i :5432   # macOS/Linux
netstat -ano | findstr 5432   # Windows

# Option A: Stop the conflicting service
# Option B: Change the port in docker-compose.yml and .env
#   ports: ["5433:5432"]
#   POSTGRES_PORT=5433
```

### `alembic upgrade head` fails — "could not connect to server"

PostgreSQL isn't running or `.env` has wrong connection info.

```bash
# Check container is running and healthy
docker compose ps

# Test connection manually
psql -h localhost -U knowledgeai -d knowledgeai -c "SELECT 1;"

# Verify .env values match docker-compose.yml
cat .env | grep POSTGRES
```

### "column embedding does not exist" or pgvector errors

The pgvector extension isn't installed in your database.

```bash
# Check if extension exists
docker compose exec postgres psql -U knowledgeai -d knowledgeai \
  -c "SELECT * FROM pg_extension WHERE extname = 'vector';"

# If missing, create it manually
docker compose exec postgres psql -U knowledgeai -d knowledgeai \
  -c "CREATE EXTENSION IF NOT EXISTS vector;"

# Or re-run init script by recreating the container
docker compose down -v
docker compose up -d postgres
```

### Alembic migration fails on vector column

If you see `type "vector" does not exist`:

1. Ensure `CREATE EXTENSION IF NOT EXISTS vector;` runs before the migration
2. Check `alembic/versions/0001_initial_schema.py` has `op.execute("CREATE EXTENSION IF NOT EXISTS vector;")` at the top
3. Ensure you're using the `pgvector/pgvector:pg16` Docker image (not plain `postgres:16`)

## Backend

### `ImportError` or `ModuleNotFoundError`

The virtual environment isn't activated or dependencies aren't installed.

```bash
cd backend
uv sync        # install/update all dependencies
uv run uvicorn app.main:app --reload  # run inside the venv
```

### "EMBEDDING_PROVIDER=ollama but Ollama is not running"

The backend starts fine but document processing or chat returns errors about the embedding provider.

```bash
# Check if Ollama is running
ollama list

# Start Ollama if needed
ollama serve

# Check the model is available
ollama pull nomic-embed-text

# Verify from backend
curl http://localhost:11434/api/tags
```

Or switch to `EMBEDDING_PROVIDER=none` in `.env` to skip embeddings.

### Document stuck in "processing" status

If the backend crashed while processing a document, it stays in `processing` state.

```bash
# Reset stuck documents via psql
psql -U knowledgeai -d knowledgeai -c "
  UPDATE documents
  SET status='failed', error_message='Processing interrupted; please retry'
  WHERE status='processing';
"
```

Then use the **Retry** button in the Documents page.

### "scanned or image-only PDF" error

The PDF contains images instead of embedded text. OCR is not implemented.

Options:
- Use a PDF with selectable text
- Pre-process the PDF with an OCR tool (e.g., `ocrmypdf`) before uploading
- Convert to text with a dedicated tool

### Very slow processing for large files

Document processing runs synchronously in a background task. A 200-page PDF may take 30–60 seconds depending on your hardware and the embedding model.

Progress is reflected in the document's status. The frontend polls every 5 seconds. If processing takes very long, check:
- File size (should be ≤ 50 MB by default)
- Ollama model is loaded (first request is slow, subsequent ones are fast)
- Available RAM (models need 4–8 GB depending on size)

## Frontend

### Frontend shows "Network Error" or blank data

The backend isn't running or is running on a different port.

```bash
# Verify backend is running
curl http://localhost:8000/api/v1/health

# Check VITE_API_URL in frontend/.env.local (if customized)
# Default is http://localhost:8000/api/v1
```

### CORS error in browser console

The backend's `CORS_ORIGINS` setting doesn't include the frontend URL.

```bash
# In .env:
CORS_ORIGINS=http://localhost:5173

# Restart the backend after changing .env
```

### Frontend build fails with TypeScript errors

```bash
cd frontend
npm run typecheck   # see all type errors
npm run lint        # see ESLint errors
```

Common causes:
- Updated backend schema without updating `src/types/index.ts`
- Mismatched API response shape

### `npm install` fails — engine version mismatch

Check your Node.js version:
```bash
node --version  # needs 20+
```

Use nvm or fnm to manage Node versions:
```bash
nvm install 20
nvm use 20
```

## AI / RAG

### Answers are not using uploaded documents

Check the processing pipeline:
1. Is the document status **Completed** (not Pending/Failed)?
2. Does the document have chunk_count > 0?
3. Is `EMBEDDING_PROVIDER` set to `ollama` or `openai` (not `none`)?
4. Are embeddings stored? Check in psql: `SELECT COUNT(*) FROM document_chunks WHERE embedding IS NOT NULL;`

Also check the retrieval threshold — if `RETRIEVAL_SCORE_THRESHOLD` is too high, all chunks get filtered out.

### "Knowledge base does not contain enough information"

This is the expected no-evidence response. It means:
- No chunks scored above `RETRIEVAL_SCORE_THRESHOLD` for your question
- The document was processed with `EMBEDDING_PROVIDER=none` (no vectors)
- The question is about content not present in uploaded documents

Try:
- Lowering `RETRIEVAL_SCORE_THRESHOLD` (e.g., 0.20)
- Rephrasing the question to be more specific
- Verifying the document processed successfully and has chunks

### LLM returns garbled or incomplete answers

- Check that the LLM model is fully downloaded: `ollama list`
- Try a different model (e.g., `llama3.1` instead of `llama3.2`)
- Increase `LLM_MAX_TOKENS` if the answer is being cut off
- Check Ollama server logs: `ollama serve` (run in foreground to see logs)

### Chat returns "LLM provider unavailable"

```bash
# Check Ollama is running
ollama list

# Check the model is present
ollama pull llama3.2

# Test directly
curl http://localhost:11434/api/generate -d '{"model":"llama3.2","prompt":"hi","stream":false}'
```

## Tests

### Backend tests fail with "could not connect to server"

```bash
# Use mock providers for tests (no DB needed for unit tests)
export EMBEDDING_PROVIDER=none
export LLM_PROVIDER=none

# Or set up the test database
POSTGRES_DB=knowledgeai_test uv run alembic upgrade head
```

### Frontend tests fail with "Cannot find module 'msw/node'"

```bash
cd frontend
npm install  # ensure msw is installed
```

### Type errors in test files

Tests use the same strict TypeScript config as production code. Fix the underlying type error rather than adding `// @ts-ignore`.
