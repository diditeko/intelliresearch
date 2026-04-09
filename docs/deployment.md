# Deployment Guide

## Quick Start (Local)

### Prerequisites
- Python 3.12+
- `make` (optional, but recommended)

### Setup

```bash
# 1. Clone and enter the repo
git clone <repo-url>
cd intelliresearch

# 2. Install dependencies
make install
# or: pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your API keys (see Environment Variables below)

# 4. Run the API
make run
# or: uvicorn api.main:app --reload --port 8000
```

The API is now available at `http://localhost:8000`.
Interactive docs: `http://localhost:8000/docs`

---

## Environment Variables

Copy `.env.example` to `.env` and fill in the required values.

### Required

| Variable | Description |
|---|---|
| `claude_apikey` | Anthropic API key (from console.anthropic.com) |
| `TAVILY_API_KEY` | Tavily search API key (tavily.com) |

### Optional

| Variable | Default | Description |
|---|---|---|
| `llm_model` | `claude-sonnet-4-5-20250929` | Claude model ID |
| `llmaparse` | — | LlamaParse API key (required only if parsing raw PDFs) |
| `model_embedding` | `BAAI/bge-small-en-v1.5` | HuggingFace embedding model |
| `model_reranker` | `ms-marco-MultiBERT-L-12` | FlashRank reranker model |
| `DATABASE_URL` | SQLite (auto) | Full DB connection URL (see Database section) |
| `APP_PORT` | `8000` | Port the API listens on |
| `LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `ALLOWED_ORIGINS` | `*` | CORS allowed origins (comma-separated for prod) |

---

## Database Configuration

### Development (default — SQLite)

No configuration needed. A SQLite database is created automatically at
`data/intelliresearch.db` on first startup.

### Production (PostgreSQL)

Set `DATABASE_URL` in `.env`:

```bash
DATABASE_URL=postgresql+asyncpg://user:password@host:5432/intelliresearch
```

Or set individual `POSTGRES_*` vars (used by docker-compose):

```bash
POSTGRES_USER=intelliresearch
POSTGRES_PASSWORD=yourpassword
POSTGRES_DB=intelliresearch
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
```

The application auto-detects which backend to use at startup — no code changes needed.

---

## Docker Deployment

### Single container (with SQLite)

```bash
# Build the image
make build-docker
# or: docker build -t intelliresearch .

# Run with SQLite
docker run -d \
  --name intelliresearch \
  -p 8000:8000 \
  -v $(pwd)/data:/app/data \
  -v $(pwd)/src/Rag/db_qdrant:/app/src/Rag/db_qdrant \
  -e claude_apikey=sk-ant-... \
  -e TAVILY_API_KEY=tvly-... \
  intelliresearch
```

### Full stack with Docker Compose (PostgreSQL + app)

```bash
# 1. Set required keys in .env
echo "claude_apikey=sk-ant-..." >> .env
echo "TAVILY_API_KEY=tvly-..."  >> .env
echo "POSTGRES_PASSWORD=secret" >> .env

# 2. Start everything
make run-docker
# or: docker compose up -d

# 3. Check logs
make logs
# or: docker compose logs -f app

# 4. Stop
make down
# or: docker compose down
```

**Persistent volumes:**

| Volume | Mounts to | Contains |
|---|---|---|
| `./data` | `/app/data` | SQLite DB, reports, uploaded docs |
| `./src/Rag/db_qdrant` | `/app/src/Rag/db_qdrant` | Qdrant vector index |
| `./logs` | `/app/logs` | Rotating log files |
| `postgres_data` | PostgreSQL data dir | DB files (Docker-managed) |

---

## Production Checklist

### Security

- [ ] Set `ALLOWED_ORIGINS` to your frontend domain (not `*`)
- [ ] Add authentication middleware or reverse proxy (nginx, Cloudflare Access)
  — the API has no auth layer by default
- [ ] Rotate API keys regularly; never commit `.env` to version control
- [ ] Use `POSTGRES_PASSWORD` from a secrets manager (Docker Secrets, Vault, etc.)

### Performance

- [ ] Use PostgreSQL instead of SQLite for any concurrent load
- [ ] Set `LOG_LEVEL=WARNING` in production to reduce I/O
- [ ] Mount `db_qdrant` on fast local storage (SSD), not network storage
- [ ] Increase uvicorn workers: `--workers 2` (note: Qdrant embedded is single-process)

### Reverse Proxy (nginx example)

```nginx
server {
    listen 443 ssl;
    server_name research.example.com;

    location / {
        proxy_pass         http://localhost:8000;
        proxy_set_header   Host $host;
        proxy_set_header   X-Real-IP $remote_addr;
        proxy_read_timeout 300;   # research runs can take 1-3 min
    }

    location /ws/ {
        proxy_pass          http://localhost:8000;
        proxy_http_version  1.1;
        proxy_set_header    Upgrade $http_upgrade;
        proxy_set_header    Connection "upgrade";
    }
}
```

---

## RAG Pipeline Setup

The RAG system requires a one-time indexing step before agents can use the knowledge base.

### Step 1 — Add documents

```bash
# Place raw PDFs/DOCX/etc in data/raw/
cp your-document.pdf data/raw/
```

Or upload via the API:
```bash
curl -X POST http://localhost:8000/api/v1/documents/upload \
  -F "files=@your-document.pdf"
```

### Step 2 — Parse to Markdown

```bash
make parse-docs
# Requires: llmaparse API key in .env
# Output: data/processed/*.md
```

### Step 3 — Build vector index

```bash
make build-rag
# Builds: src/Rag/db_qdrant/ (Qdrant) + src/Rag/bm25_docs.pkl (BM25 cache)
```

### Step 4 — Restart the API

The `HybridRetriever` loads documents at startup. Restart after adding new content.

```bash
make down && make run-docker   # Docker
# or
make run                        # local
```

---

## Health Checks

```bash
# Quick liveness probe
curl http://localhost:8000/api/v1/health/ping

# Full system health (DB + orchestrator + RAG)
curl http://localhost:8000/api/v1/health
```

Expected response for a fully initialized system:
```json
{
  "status": "healthy",
  "components": [
    {"name": "database",      "status": "healthy"},
    {"name": "orchestrator",  "status": "healthy"},
    {"name": "rag_retriever", "status": "healthy"}
  ]
}
```

If `rag_retriever` shows `degraded`, the knowledge base is empty — the system
still works using web search only.

---

## Updating

```bash
git pull

# Reinstall if requirements changed
pip install -r requirements.txt

# Rebuild Docker image
make build-docker && make run-docker
```

Database migrations are handled automatically — `create_all_tables()` runs on
every startup and creates any missing tables without dropping existing data.

---

## Troubleshooting

**`ModuleNotFoundError: No module named 'aiosqlite'`**
→ Run `pip install -r requirements.txt` again.

**`Error: DATABASE_URL not set, using SQLite`**
→ This is informational, not an error. SQLite is the default.

**API returns 500 on `/health`**
→ Check `logs/intelliresearch.log`. Common causes: missing API key, Qdrant path permissions.

**Research workflow hangs after 3+ minutes**
→ Usually an LLM rate limit. Check `LOG_LEVEL=DEBUG` output for Anthropic API errors.

**Docker container exits immediately**
→ Run `docker logs intelliresearch` — likely a missing env var (`claude_apikey`).

**`pg_isready` healthcheck fails on docker compose up**
→ PostgreSQL takes ~10s to initialize. The app container will retry. Wait and re-check with `make logs`.
