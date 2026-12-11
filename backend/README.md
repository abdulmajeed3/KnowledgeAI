# KnowledgeAI Backend

FastAPI backend for the KnowledgeAI RAG knowledge management system.

## Quick start

```bash
cd backend

# Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate   # Windows
# source .venv/bin/activate  # Linux/macOS

# Install dependencies
pip install -e ".[dev]"

# Copy and configure environment
cp ../.env.example .env
# Edit .env with your settings

# Start PostgreSQL (from repo root)
docker compose up -d postgres

# Run migrations
alembic upgrade head

# Start the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

API docs: http://localhost:8000/api/docs

## Running tests

```bash
pytest tests/ -v
```

## Linting

```bash
ruff check app/ tests/
ruff format --check app/ tests/
```
