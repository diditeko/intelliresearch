"""
Health Check Routes

GET /api/v1/health       — full system health (DB, orchestrator, RAG)
GET /api/v1/health/ping  — minimal liveness probe (no dependencies)
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from api.dependencies import get_db, get_orchestrator
from api.schemas import HealthResponse, ComponentStatus

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/health/ping", summary="Liveness probe")
async def ping():
    """Minimal liveness probe — returns 200 if the process is alive."""
    return {"status": "ok", "timestamp": datetime.utcnow().isoformat()}


@router.get("/health", response_model=HealthResponse, summary="Full system health")
async def health_check(db: AsyncSession = Depends(get_db)):
    """
    Check the health of all system components:
    - Database connectivity
    - Orchestrator / agents status
    - RAG retriever availability
    """
    components: list[ComponentStatus] = []
    overall = "healthy"

    # ---- Database ----
    try:
        await db.execute(text("SELECT 1"))
        components.append(ComponentStatus(name="database", status="healthy", detail="Connection OK"))
    except Exception as e:
        components.append(ComponentStatus(name="database", status="unhealthy", detail=str(e)))
        overall = "degraded"

    # ---- Orchestrator / Agents ----
    try:
        orchestrator = get_orchestrator()
        agent_statuses = orchestrator.get_agent_statuses()
        components.append(ComponentStatus(
            name="orchestrator",
            status="healthy",
            detail=f"{len(agent_statuses)} agents initialized",
        ))
    except RuntimeError as e:
        components.append(ComponentStatus(name="orchestrator", status="unhealthy", detail=str(e)))
        overall = "degraded"
    except Exception as e:
        components.append(ComponentStatus(name="orchestrator", status="unhealthy", detail=str(e)))
        overall = "degraded"

    # ---- RAG Retriever ----
    try:
        orchestrator = get_orchestrator()
        has_retriever = orchestrator.research_agent.retriever is not None
        if has_retriever:
            components.append(ComponentStatus(name="rag_retriever", status="healthy", detail="HybridRetriever loaded"))
        else:
            components.append(ComponentStatus(name="rag_retriever", status="degraded", detail="No retriever — running without RAG"))
            if overall == "healthy":
                overall = "degraded"
    except Exception:
        components.append(ComponentStatus(name="rag_retriever", status="unknown", detail="Could not determine status"))

    return HealthResponse(
        status=overall,
        version="1.0.0",
        agents_count=5,
        timestamp=datetime.utcnow().isoformat(),
        components=components,
    )
