# =============================================================================
# IntelliResearch AI Platform — Makefile
# =============================================================================
# Usage: make <target>
# =============================================================================

.PHONY: help \
        install install-dev \
        run run-cli \
        dev up up-dev down down-volumes \
        build build-backend build-frontend \
        logs logs-all shell db-shell qdrant-shell \
        fe-install fe-dev fe-build fe-type-check \
        parse-docs build-rag \
        test test-unit test-integration test-cov \
        lint format \
        clean

# Default target
help:
	@echo ""
	@echo "IntelliResearch AI Platform"
	@echo "================================"
	@echo "Local development"
	@echo "  make install          Install production Python deps"
	@echo "  make install-dev      Install dev + test deps"
	@echo "  make run              Run backend API (uvicorn, hot-reload)"
	@echo "  make fe-dev           Run Vite dev server (http://localhost:3000)"
	@echo "  make dev              Run backend + frontend concurrently"
	@echo ""
	@echo "Docker"
	@echo "  make up               Build + start full stack (production mode)"
	@echo "  make up-dev           Build + start with dev overrides (hot-reload)"
	@echo "  make down             Stop containers"
	@echo "  make down-volumes     Stop containers + delete volumes"
	@echo "  make build            Rebuild all images"
	@echo "  make build-backend    Rebuild backend image only"
	@echo "  make build-frontend   Rebuild frontend image only"
	@echo "  make logs             Tail backend logs"
	@echo "  make logs-all         Tail all service logs"
	@echo "  make shell            Shell into backend container"
	@echo "  make db-shell         psql session in db container"
	@echo "  make qdrant-shell     curl Qdrant healthcheck"
	@echo ""
	@echo "RAG"
	@echo "  make parse-docs       Parse data/raw/ → data/processed/"
	@echo "  make build-rag        Build Qdrant vector index"
	@echo ""
	@echo "Testing"
	@echo "  make test             Run full test suite (unit + integration)"
	@echo "  make test-unit        Unit tests only"
	@echo "  make test-integration Integration tests only"
	@echo "  make test-cov         Tests with HTML coverage report"
	@echo ""
	@echo "Quality"
	@echo "  make lint             ruff check + format --check"
	@echo "  make format           ruff format (auto-fix)"
	@echo ""
	@echo "  make clean            Remove caches and log files"
	@echo ""

# ---------------------------------------------------------------------------
# Local development
# ---------------------------------------------------------------------------

install:
	pip install -r requirements.txt

install-dev:
	pip install -r requirements-dev.txt

run:
	@echo "Starting API on http://localhost:8000 ..."
	uvicorn api.main:app --reload --host 0.0.0.0 --port 8000

run-cli:
	@echo "Usage: make run-cli QUERY='your research question'"
	python main.py "$(QUERY)"

# Run backend + frontend simultaneously (requires two terminals otherwise)
dev:
	@echo "Starting backend on :8000 and frontend on :3000 ..."
	@(trap 'kill 0' SIGINT; \
	  uvicorn api.main:app --reload --host 0.0.0.0 --port 8000 & \
	  cd frontend && npm run dev)

# ---------------------------------------------------------------------------
# Docker — full stack
# ---------------------------------------------------------------------------

# Production: nginx(80) → frontend + app → db + qdrant
up:
	@echo "Starting full stack (production) ..."
	docker compose up --build -d
	@echo ""
	@echo "  Web UI  → http://localhost"
	@echo "  API     → http://localhost/api/v1"
	@echo "  Docs    → http://localhost/docs"
	@echo "  Logs:     make logs-all"

# Development overrides: hot-reload backend, direct DB/Qdrant ports
up-dev:
	docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build -d
	@echo ""
	@echo "  API     → http://localhost:8000 (hot-reload)"
	@echo "  Postgres → localhost:5433"
	@echo "  Qdrant   → http://localhost:6333"

down:
	docker compose down

down-volumes:
	docker compose down -v
	@echo "All volumes deleted."

build:
	docker compose build

build-backend:
	docker compose build app

build-frontend:
	docker compose build frontend

logs:
	docker compose logs -f app

logs-all:
	docker compose logs -f

shell:
	docker compose exec app bash

db-shell:
	docker compose exec db psql -U postgres -d intelliresearch

qdrant-shell:
	docker compose exec qdrant curl -s http://localhost:6333/healthz | python3 -m json.tool

# ---------------------------------------------------------------------------
# RAG Pipeline
# ---------------------------------------------------------------------------

parse-docs:
	@echo "Parsing documents from data/raw/ → data/processed/ ..."
	python src/Rag/parsing.py

build-rag:
	@echo "Building Qdrant vector index from data/processed/ ..."
	python src/Rag/embedding.py

# ---------------------------------------------------------------------------
# Testing
# ---------------------------------------------------------------------------

test:
	pytest tests/unit tests/integration -q --tb=short

test-unit:
	pytest tests/unit -q --tb=short

test-integration:
	pytest tests/integration -q --tb=short

test-cov:
	pytest tests/unit tests/integration \
	  --cov=src --cov=api \
	  --cov-report=html:htmlcov \
	  --cov-report=term-missing \
	  -q
	@echo "Coverage report: htmlcov/index.html"

# ---------------------------------------------------------------------------
# Frontend
# ---------------------------------------------------------------------------

fe-install:
	cd frontend && npm ci

fe-dev:
	cd frontend && npm run dev

fe-build:
	cd frontend && npm run build

fe-type-check:
	cd frontend && npm run type-check

# ---------------------------------------------------------------------------
# Quality
# ---------------------------------------------------------------------------

lint:
	ruff check src/ api/
	ruff format --check src/ api/
	cd frontend && npm run type-check

format:
	ruff format src/ api/

# ---------------------------------------------------------------------------
# Cleanup
# ---------------------------------------------------------------------------

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	find . -name "*.pyo" -delete 2>/dev/null || true
	rm -rf .pytest_cache .coverage htmlcov .mypy_cache .ruff_cache
	rm -f logs/*.log
	@echo "Cleaned."
