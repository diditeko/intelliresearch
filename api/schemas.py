"""
API-layer Pydantic schemas

These are the request/response shapes exposed at the HTTP boundary.
They intentionally differ from src/db/schemas.py (which are DB-layer shapes).

Rule: API schemas stay thin — they reference or extend DB schemas where possible.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------

class ComponentStatus(BaseModel):
    name: str
    status: str           # healthy | degraded | unhealthy | unknown
    detail: Optional[str] = None


class HealthResponse(BaseModel):
    status: str           # healthy | degraded | unhealthy
    version: str
    agents_count: int
    timestamp: str
    components: List[ComponentStatus] = []


# ---------------------------------------------------------------------------
# Research (requests)
# ---------------------------------------------------------------------------

class ResearchRequest(BaseModel):
    """Start a full research workflow."""
    query: str = Field(..., min_length=5, max_length=2000, description="Research query or question")
    output_format: str = Field("markdown", pattern=r"^(markdown|html|pdf|docx)$")
    config: Optional[Dict[str, Any]] = Field(None, description="Optional workflow config overrides")


class SingleAgentRequest(BaseModel):
    """Run a single agent in isolation."""
    query: str = Field(..., min_length=5, description="Task or question for the agent")
    context: Optional[Dict[str, Any]] = None


# ---------------------------------------------------------------------------
# Research (responses)
# ---------------------------------------------------------------------------

class ResearchSessionResponse(BaseModel):
    """Full research session with all nested agent results."""
    id: str
    query: str
    status: str
    output_format: str
    created_at: str
    completed_at: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    config: Optional[Dict[str, Any]] = None

    # Nested agent results (populated when status=completed)
    research_result: Optional[Dict[str, Any]] = None
    analysis_result: Optional[Dict[str, Any]] = None
    fact_check_result: Optional[Dict[str, Any]] = None
    visualizations: Optional[List[Dict[str, Any]]] = None
    report: Optional[Dict[str, Any]] = None


class SessionListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[Dict[str, Any]]


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class ExportRequest(BaseModel):
    """Request to export a report to a file."""
    format: str = Field("markdown", pattern=r"^(markdown|html|pdf|docx)$")
    filename: Optional[str] = Field(None, description="Base filename (without extension)")


class ReportPreview(BaseModel):
    id: str
    session_id: str
    title: Optional[str] = None
    output_format: str
    word_count: Optional[int] = None
    sections_count: int = 0
    preview: Optional[str] = None
    created_at: str
    file_path: Optional[str] = None


class ReportListResponse(BaseModel):
    total: int
    page: int
    page_size: int
    items: List[ReportPreview]


# ---------------------------------------------------------------------------
# Agents
# ---------------------------------------------------------------------------

class AgentStatusResponse(BaseModel):
    name: str
    role: str
    status: str
    current_task: Optional[str] = None
    tasks_completed: int = 0
    success_rate: str = "N/A"
