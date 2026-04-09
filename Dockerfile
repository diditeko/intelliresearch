# =============================================================================
# IntelliResearch AI Platform — Dockerfile
# =============================================================================
# Multi-stage build:
#   builder  — install Python dependencies
#   runtime  — lean final image (~400 MB vs ~1.5 GB single-stage)
#
# Build:  docker build -t intelliresearch .
# Run:    docker run -p 8000:8000 --env-file .env intelliresearch
# =============================================================================

# ---------------------------------------------------------------------------
# Stage 1 — builder
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS builder

# Build-time system deps (compilers needed for some Python packages)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

# Copy only requirements first — Docker layer caching:
# if requirements haven't changed, this layer is reused
COPY requirements.txt .

# Install into /build/venv (isolated from system Python)
RUN python -m venv /build/venv \
    && /build/venv/bin/pip install --upgrade pip \
    && /build/venv/bin/pip install --no-cache-dir -r requirements.txt


# ---------------------------------------------------------------------------
# Stage 2 — runtime
# ---------------------------------------------------------------------------
FROM python:3.12-slim AS runtime

# Runtime system deps only
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Non-root user for security
RUN groupadd -r appgroup && useradd -r -g appgroup -d /app -s /sbin/nologin appuser

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /build/venv /app/venv

# Copy application source
COPY --chown=appuser:appgroup . .

# Create required data directories and set permissions
RUN mkdir -p \
    data/raw \
    data/processed \
    data/documents \
    data/reports/charts \
    data/cache \
    logs \
    src/Rag/db_qdrant \
    && chown -R appuser:appgroup /app

# Python environment
ENV PATH="/app/venv/bin:$PATH"
ENV PYTHONPATH="/app"
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# FastAPI settings (can be overridden via docker-compose or --env-file)
ENV HOST=0.0.0.0
ENV PORT=8000
ENV LOG_LEVEL=info
ENV WORKERS=1

# Expose API port
EXPOSE 8000

# Switch to non-root user
USER appuser

# Health check — calls the /api/v1/health/ping endpoint
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:${PORT}/api/v1/health/ping || exit 1

# Start uvicorn
CMD ["sh", "-c", \
     "uvicorn api.main:app \
      --host ${HOST} \
      --port ${PORT} \
      --log-level ${LOG_LEVEL} \
      --workers ${WORKERS}"]
