# Local Setup

Complete instructions for setting up KnowledgeAI on your local machine.

## Prerequisites

| Tool | Version | Purpose |
|------|---------|---------|
| Python | 3.12+ | Backend runtime |
| Node.js | 20+ | Frontend tooling |
| npm | 10+ | Frontend package manager |
| Docker | 24+ | PostgreSQL + pgvector |
| Docker Compose | v2 | Local database orchestration |
| uv | 0.5+ | Python package manager (fast, reproducible) |
| Ollama | latest | Local LLM and embedding models (optional but recommended) |

### Install uv (Python package manager)
```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### Install Ollama (for local AI features)
Download from https://ollama.ai and install for your platform.

After installation, pull the required models:
```bash
# Embedding model (required for vector search)
ollama pull nomic-embed-text

# LLM for answer generation
ollama pull llama3.2
```

Verify Ollama is running:
```bash
ollama list
# Should show nomic-embed-text and llama3.2
```

## Step 1: Clone the Repository

```bash
git clone https://github.com/your-username/KnowledgeAI.git
cd KnowledgeAI
```

## Step 2: Configure Environment

```bash
cp .env.example .env
```

Edit `.env` with your values. The defaults work for the standard local setup:

```env
# Database (matches Docker Compose defaults)
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=knowledgeai
POSTGRES_USER=knowledgeai
POSTGRES_PASSWORD=changeme_in_dev

# Application
APP_SECRET_KEY=generate_a_random_string_here
APP_ENV=development

# Embedding (uses Ollama by default)
EMBEDDING_PROVIDER=ollama
EMBEDDING_MODEL=nomic-embed-text
EMBEDDING_DIMENSIONS=768
OLLAMA_BASE_URL=http://localhost:11434

# LLM (uses Ollama by default)
LLM_PROVIDER=ollama
LLM_MODEL=llama3.2
```

To generate a secure `APP_SECRET_KEY`:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

## Step 3: Start PostgreSQL with pgvector

```bash
docker compose up -d postgres
```

Wait for the health check to pass:
```bash
docker compose ps
# postgres should show "(healthy)"
```

Verify pgvector is installed:
```bash
docker compose exec postgres psql -U knowledgeai -d knowledgeai -c "SELECT extversion FROM pg_extension WHERE extname = 'vector';"
```

## Step 4: Backend Setup

```bash
cd backend

# Create virtual environment and install all dependencies
uv sync

# Run database migrations
uv run alembic upgrade head
```

Verify the migration ran:
```bash
uv run alembic current
# Should show: xxxx (head)
```

Start the backend:
```bash
uv run uvicorn app.main:app --reload --port 8000
```

Verify it's running:
```bash
curl http://localhost:8000/api/v1/health
# {"status":"ok","database":"connected","embedding_provider":{"available":true,...},...}
```

The interactive API docs are available at: http://localhost:8000/docs

## Step 5: Frontend Setup

In a new terminal:

```bash
cd frontend

# Install dependencies
npm install

# Start dev server
npm run dev
```

Open http://localhost:5173 in your browser.

## Step 6: Verify End-to-End

1. Open http://localhost:5173
2. The dashboard should show "0 documents" and "0 conversations"
3. Click **Upload Document** and upload a PDF or TXT file
4. The document should appear with status **Pending**, then **Processing**, then **Completed**
5. Click **New Chat** and ask a question about your uploaded document
6. The answer should reference your document with a source citation

## Using Without Ollama (No AI Features)

If you don't want to install Ollama, set in `.env`:

```env
EMBEDDING_PROVIDER=none
LLM_PROVIDER=none
```

With this configuration:
- Document upload and metadata management work normally
- Keyword search is available (no semantic similarity)
- Chat returns a clear "no LLM configured" message instead of an AI answer

## Using OpenAI Instead of Ollama

```env
EMBEDDING_PROVIDER=openai
OPENAI_API_KEY=sk-your-key-here
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536

LLM_PROVIDER=openai
LLM_MODEL=gpt-4o-mini
```

**Note**: if you switch embedding models after processing documents, you must delete and reprocess all documents. Embeddings from different models are incompatible.

## Running Tests

### Backend Tests
```bash
cd backend

# Set test environment (uses separate DB or mocks)
export APP_ENV=test
export EMBEDDING_PROVIDER=none
export LLM_PROVIDER=none

uv run pytest tests/ -v
```

### Frontend Tests
```bash
cd frontend
npm test
```

## Stopping the Application

```bash
# Stop backend (Ctrl+C in the uvicorn terminal)
# Stop frontend (Ctrl+C in the npm terminal)

# Stop and remove database container
docker compose down

# Stop and remove database with data (destructive)
docker compose down -v
```

## Directory Layout After Setup

```
KnowledgeAI/
├── backend/
│   ├── uploads/          # Created automatically on first upload
│   └── .venv/            # Created by uv sync (gitignored)
├── frontend/
│   └── node_modules/     # Created by npm install (gitignored)
└── .env                  # Your local config (gitignored)
```

## Upgrading

```bash
git pull

# Backend: re-run migrations
cd backend && uv run alembic upgrade head

# Frontend: install new dependencies
cd frontend && npm install
```
