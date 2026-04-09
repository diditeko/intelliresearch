"""
IntelliResearch AI Platform — FastAPI Application

Entry point for the REST API.
Run with: uvicorn api.main:app --reload --port 8000
"""

import logging
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.utils.logger import setup_logging
from src.db.session import create_all_tables
from api.dependencies import init_singletons
from api.middleware import RequestTimingMiddleware, http_exception_handler
from api.routes import health, research, agents, reports, documents, costs, chat

# Initialize logging before anything else
setup_logging(console_level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lifespan — startup / shutdown
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Startup:
      1. Create DB tables (idempotent)
      2. Warm up orchestrator + services
    Shutdown:
      - Log goodbye (add cleanup here if needed)
    """
    logger.info("=== IntelliResearch API starting up ===")

    # 1. Ensure all DB tables exist
    try:
        await create_all_tables()
        logger.info("Database tables ready")
    except Exception as e:
        logger.error(f"DB init failed: {e}")

    # 2. Warm up singletons (LLM, Orchestrator, Services)
    try:
        await init_singletons(output_dir="data/reports")
    except Exception as e:
        logger.error(f"Singleton init failed: {e}. API may be degraded.")

    logger.info("=== API ready — docs at /docs ===")
    yield

    logger.info("=== IntelliResearch API shutting down ===")


# ---------------------------------------------------------------------------
# App instance
# ---------------------------------------------------------------------------

app = FastAPI(
    title="IntelliResearch AI Platform",
    description=(
        "AI-Powered Research Assistant with Multi-Agent Collaboration "
        "& Intelligent Knowledge Management.\n\n"
        "**Agents:** Research → Analyst → Fact-Checker → Visualizer → Writer\n\n"
        "**Stack:** Claude (Anthropic) · LangGraph · Qdrant · PostgreSQL/SQLite"
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------

# CORS — restrict in production via ALLOWED_ORIGINS env var
_origins = os.getenv("ALLOWED_ORIGINS", "*").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RequestTimingMiddleware)

# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------

@app.exception_handler(ValueError)
async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    """Convert validation ValueErrors to 400 responses."""
    return JSONResponse(
        status_code=400,
        content={"error": "bad_request", "detail": str(exc)},
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    return await http_exception_handler(request, exc)


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

API_PREFIX = "/api/v1"

app.include_router(health.router,     prefix=API_PREFIX, tags=["Health"])
app.include_router(research.router,   prefix=API_PREFIX, tags=["Research"])
app.include_router(reports.router,    prefix=API_PREFIX, tags=["Reports"])
app.include_router(documents.router,  prefix=API_PREFIX, tags=["Documents"])
app.include_router(agents.router,     prefix=API_PREFIX, tags=["Agents"])
app.include_router(costs.router,      prefix=API_PREFIX, tags=["Costs"])
app.include_router(chat.router,       prefix=API_PREFIX, tags=["Chat"])


# ---------------------------------------------------------------------------
# Root
# ---------------------------------------------------------------------------

@app.get("/", tags=["Root"], summary="API root")
async def root():
    return {
        "name": "IntelliResearch AI Platform",
        "version": "1.0.0",
        "docs": "/docs",
        "health": "/api/v1/health",
    }
