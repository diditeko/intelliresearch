"""
Agent Status Routes

GET /api/v1/agents              — list all agents and their status
GET /api/v1/agents/{agent_name} — get status of a specific agent
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, HTTPException

from api.dependencies import get_orchestrator
from api.schemas import AgentStatusResponse
from src.agents.orchestrator import Orchestrator

logger = logging.getLogger(__name__)
router = APIRouter()

VALID_AGENTS = {"research", "analyst", "writer", "fact_checker", "visualizer"}


@router.get(
    "/agents",
    response_model=List[AgentStatusResponse],
    summary="List all agent statuses",
)
async def get_agents_status(
    orchestrator: Orchestrator = Depends(get_orchestrator),
):
    """
    Get the current status of all 5 specialized agents:
    Research, Analyst, Writer, Fact-Checker, Visualizer.
    """
    statuses = orchestrator.get_agent_statuses()
    return [AgentStatusResponse(**s) for s in statuses]


@router.get(
    "/agents/{agent_name}",
    response_model=AgentStatusResponse,
    summary="Get a specific agent's status",
)
async def get_agent_status(
    agent_name: str,
    orchestrator: Orchestrator = Depends(get_orchestrator),
):
    """
    Get the status of a single agent by name.
    Valid names: `research`, `analyst`, `writer`, `fact_checker`, `visualizer`
    """
    if agent_name not in VALID_AGENTS:
        raise HTTPException(
            status_code=400,
            detail=f"Unknown agent '{agent_name}'. Valid: {sorted(VALID_AGENTS)}",
        )

    agent_map = {
        "research":     orchestrator.research_agent,
        "analyst":      orchestrator.analyst_agent,
        "writer":       orchestrator.writer_agent,
        "fact_checker": orchestrator.fact_checker_agent,
        "visualizer":   orchestrator.visualizer_agent,
    }

    agent = agent_map[agent_name]
    return AgentStatusResponse(**agent.get_status())
