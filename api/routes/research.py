"""
Research Routes

POST   /api/v1/research                         — run full workflow
GET    /api/v1/research/sessions                — list sessions (paginated)
GET    /api/v1/research/sessions/{session_id}   — get session detail
DELETE /api/v1/research/sessions/{session_id}   — delete session
POST   /api/v1/research/sessions/{session_id}/retry — retry failed session
POST   /api/v1/research/single/{agent_name}     — run single agent
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession

from api.dependencies import get_db, get_research_service
from api.schemas import (
    ResearchRequest,
    ResearchSessionResponse,
    SessionListResponse,
    SingleAgentRequest,
)
from src.services.research_service import ResearchService
from src.db.schemas import ResearchSessionRead

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# POST /research — run full workflow (async, with DB persistence)
# ---------------------------------------------------------------------------

@router.post(
    "/research",
    response_model=ResearchSessionResponse,
    status_code=201,
    summary="Run full research workflow",
)
async def run_research(
    request: ResearchRequest,
    db: AsyncSession = Depends(get_db),
    service: ResearchService = Depends(get_research_service),
):
    """
    Execute the complete 5-agent research pipeline:
    **Research → Analyst → Fact-Checker → Visualizer → Writer**

    Results are persisted to the database and returned in the response.
    The session `id` can be used to fetch the report later.

    - Typical run time: 1–3 minutes depending on query complexity.
    - Set `output_format` to control the report format.
    """
    logger.info(f"POST /research — query='{request.query[:60]}'")

    try:
        session = await service.run_research(
            db=db,
            query=request.query,
            output_format=request.output_format,
            config=request.config,
        )
        return _session_to_response(session)

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Research workflow failed: {e}")
        raise HTTPException(status_code=500, detail=f"Workflow failed: {e}")


# ---------------------------------------------------------------------------
# GET /research/sessions — list
# ---------------------------------------------------------------------------

@router.get(
    "/research/sessions",
    response_model=SessionListResponse,
    summary="List research sessions",
)
async def list_sessions(
    status: Optional[str] = Query(None, pattern="^(running|completed|failed)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    service: ResearchService = Depends(get_research_service),
):
    """
    List research sessions with optional status filter and pagination.

    - `status`: filter by `running` | `completed` | `failed`
    - `page` / `page_size`: pagination controls
    """
    paginated = await service.list_sessions(db, status=status, page=page, page_size=page_size)
    return SessionListResponse(
        total=paginated.total,
        page=paginated.page,
        page_size=paginated.page_size,
        items=[
            {
                "id": s.id,
                "query": s.query,
                "status": s.status,
                "output_format": s.output_format,
                "created_at": s.created_at.isoformat(),
                "completed_at": s.completed_at.isoformat() if s.completed_at else None,
            }
            for s in paginated.items
        ],
    )


# ---------------------------------------------------------------------------
# GET /research/sessions/{session_id} — detail
# ---------------------------------------------------------------------------

@router.get(
    "/research/sessions/{session_id}",
    response_model=ResearchSessionResponse,
    summary="Get session detail",
)
async def get_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    service: ResearchService = Depends(get_research_service),
):
    """
    Fetch a research session with all nested agent results
    (research, analysis, fact-check, visualizations, report).
    """
    session = await service.get_session(db, session_id, full=True)
    if session is None:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")
    return _session_to_response(session)


# ---------------------------------------------------------------------------
# DELETE /research/sessions/{session_id}
# ---------------------------------------------------------------------------

@router.delete(
    "/research/sessions/{session_id}",
    status_code=204,
    summary="Delete session",
)
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    service: ResearchService = Depends(get_research_service),
):
    """
    Permanently delete a session and all its agent results.
    This cannot be undone.
    """
    deleted = await service.delete_session(db, session_id)
    if not deleted:
        raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found")


# ---------------------------------------------------------------------------
# POST /research/sessions/{session_id}/retry
# ---------------------------------------------------------------------------

@router.post(
    "/research/sessions/{session_id}/retry",
    response_model=ResearchSessionResponse,
    status_code=201,
    summary="Retry a failed session",
)
async def retry_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    service: ResearchService = Depends(get_research_service),
):
    """
    Re-run a failed session using its original query and config.
    Creates a new session — does not modify the original.
    """
    try:
        session = await service.retry_session(db, session_id)
        return _session_to_response(session)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ---------------------------------------------------------------------------
# POST /research/single/{agent_name} — run single agent (no DB)
# ---------------------------------------------------------------------------

@router.post(
    "/research/single/{agent_name}",
    summary="Run a single agent",
)
async def run_single_agent(
    agent_name: str,
    request: SingleAgentRequest,
    service: ResearchService = Depends(get_research_service),
):
    """
    Run one agent in isolation (no workflow, no DB persistence).

    Useful for testing individual agents.
    `agent_name` must be one of: `research`, `analyst`, `writer`, `fact_checker`, `visualizer`
    """
    try:
        result = await service.run_single_agent(
            agent_name=agent_name,
            query=request.query,
            context=request.context,
        )
        return {"status": "completed", "agent": agent_name, "result": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Single agent '{agent_name}' failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _session_to_response(session: ResearchSessionRead) -> dict:
    """Convert ResearchSessionRead to API response dict."""
    resp = session.model_dump()
    # Convert datetime objects to ISO strings for JSON serialization
    for key in ("created_at", "completed_at"):
        if resp.get(key) and hasattr(resp[key], "isoformat"):
            resp[key] = resp[key].isoformat()
    return resp
