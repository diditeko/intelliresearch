"""
Cost Routes

GET /api/v1/costs/summary          — global cost summary across all sessions
GET /api/v1/costs/sessions         — list per-session cost summaries
GET /api/v1/costs/sessions/{id}    — cost breakdown for a single session
"""

import logging

from fastapi import APIRouter, HTTPException

from src.core.cost_tracker import get_tracker

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/costs/summary",
    summary="Global API cost summary",
)
async def get_cost_summary():
    """
    Return aggregate token usage and estimated USD cost across all research
    sessions since the server started.
    """
    return get_tracker().global_summary()


@router.get(
    "/costs/sessions",
    summary="Per-session cost list",
)
async def list_session_costs():
    """
    Return a cost breakdown for every tracked session.
    Sessions are kept in memory until the server restarts.
    """
    return get_tracker().all_sessions()


@router.get(
    "/costs/sessions/{session_id}",
    summary="Cost breakdown for one session",
)
async def get_session_cost(session_id: str):
    """
    Return token usage and estimated USD cost for a specific research session.
    """
    summary = get_tracker().session_summary(session_id)
    if summary is None:
        raise HTTPException(
            status_code=404,
            detail=f"No cost data found for session '{session_id}'. "
                   "It may have been cleared or the server restarted.",
        )
    return summary
