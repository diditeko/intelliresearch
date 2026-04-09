"""
Pydantic v2 Schemas for the Database Layer

Organized as:
  - Base schemas (shared fields)
  - Create schemas (input — used when inserting a new record)
  - Read schemas  (output — returned by API / CRUD reads)
  - Update schemas (partial patches)

Naming convention:  <Model>Create / <Model>Read / <Model>Update
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Shared config — all Read schemas use this
# ---------------------------------------------------------------------------

class _OrmBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ===========================================================================
# ResearchSession
# ===========================================================================

class ResearchSessionCreate(BaseModel):
    query: str = Field(..., min_length=3, description="Research query or question")
    output_format: str = Field("markdown", pattern=r"^(markdown|html|pdf|docx)$")
    config: Optional[Dict[str, Any]] = None


class ResearchSessionUpdate(BaseModel):
    status: Optional[str] = Field(None, pattern=r"^(running|completed|failed)$")
    error_message: Optional[str] = None
    retry_count: Optional[int] = Field(None, ge=0)
    completed_at: Optional[datetime] = None


class ResearchSessionRead(_OrmBase):
    id: str
    query: str
    status: str
    output_format: str
    error_message: Optional[str] = None
    retry_count: int
    created_at: datetime
    completed_at: Optional[datetime] = None
    config: Optional[Dict[str, Any]] = None

    # Nested (populated when joined)
    research_result: Optional["ResearchResultRead"] = None
    analysis_result: Optional["AnalysisResultRead"] = None
    fact_check_result: Optional["FactCheckResultRead"] = None
    visualizations: List["VisualizationRead"] = []
    report: Optional["ReportRead"] = None


class ResearchSessionSummary(_OrmBase):
    """Lightweight list-view — no nested relationships"""
    id: str
    query: str
    status: str
    output_format: str
    created_at: datetime
    completed_at: Optional[datetime] = None


# ===========================================================================
# ResearchResult
# ===========================================================================

class ResearchResultCreate(BaseModel):
    session_id: str
    synthesis: Optional[str] = None
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    key_findings: Optional[List[str]] = None
    sources: Optional[List[Dict[str, Any]]] = None


class ResearchResultUpdate(BaseModel):
    synthesis: Optional[str] = None
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    key_findings: Optional[List[str]] = None
    sources: Optional[List[Dict[str, Any]]] = None


class ResearchResultRead(_OrmBase):
    id: str
    session_id: str
    synthesis: Optional[str] = None
    confidence_score: Optional[float] = None
    key_findings: Optional[List[str]] = None
    sources: Optional[List[Dict[str, Any]]] = None
    created_at: datetime


# ===========================================================================
# AnalysisResult
# ===========================================================================

class AnalysisResultCreate(BaseModel):
    session_id: str
    analysis_type: Optional[str] = None
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    patterns: Optional[List[str]] = None
    trends: Optional[List[str]] = None
    insights: Optional[List[str]] = None
    recommendations: Optional[List[str]] = None
    input_data: Optional[Dict[str, Any]] = None


class AnalysisResultUpdate(BaseModel):
    analysis_type: Optional[str] = None
    confidence_score: Optional[float] = Field(None, ge=0.0, le=1.0)
    patterns: Optional[List[str]] = None
    trends: Optional[List[str]] = None
    insights: Optional[List[str]] = None
    recommendations: Optional[List[str]] = None


class AnalysisResultRead(_OrmBase):
    id: str
    session_id: str
    analysis_type: Optional[str] = None
    confidence_score: Optional[float] = None
    patterns: Optional[List[str]] = None
    trends: Optional[List[str]] = None
    insights: Optional[List[str]] = None
    recommendations: Optional[List[str]] = None
    input_data: Optional[Dict[str, Any]] = None
    created_at: datetime


# ===========================================================================
# FactCheckResult
# ===========================================================================

class FactCheckResultCreate(BaseModel):
    session_id: str
    overall_accuracy: Optional[float] = Field(None, ge=0.0, le=1.0)
    verdict: Optional[str] = Field(None, pattern=r"^(pass|fail|warning)$")
    claims: Optional[List[Dict[str, Any]]] = None
    assessment: Optional[str] = None


class FactCheckResultUpdate(BaseModel):
    overall_accuracy: Optional[float] = Field(None, ge=0.0, le=1.0)
    verdict: Optional[str] = Field(None, pattern=r"^(pass|fail|warning)$")
    claims: Optional[List[Dict[str, Any]]] = None
    assessment: Optional[str] = None


class FactCheckResultRead(_OrmBase):
    id: str
    session_id: str
    overall_accuracy: Optional[float] = None
    verdict: Optional[str] = None
    claims: Optional[List[Dict[str, Any]]] = None
    assessment: Optional[str] = None
    created_at: datetime


# ===========================================================================
# Visualization
# ===========================================================================

class VisualizationCreate(BaseModel):
    session_id: str
    title: Optional[str] = None
    chart_type: Optional[str] = None
    output_path: Optional[str] = None
    narrative: Optional[str] = None
    dataset: Optional[Dict[str, Any]] = None


class VisualizationRead(_OrmBase):
    id: str
    session_id: str
    title: Optional[str] = None
    chart_type: Optional[str] = None
    output_path: Optional[str] = None
    narrative: Optional[str] = None
    dataset: Optional[Dict[str, Any]] = None
    created_at: datetime


# ===========================================================================
# Report
# ===========================================================================

class ReportCreate(BaseModel):
    session_id: str
    title: Optional[str] = None
    output_format: str = "markdown"
    full_report: Optional[str] = None
    file_path: Optional[str] = None
    word_count: Optional[int] = Field(None, ge=0)
    sections: Optional[List[Dict[str, str]]] = None
    outline: Optional[List[str]] = None
    executive_summary: Optional[str] = None
    conclusion: Optional[str] = None


class ReportUpdate(BaseModel):
    file_path: Optional[str] = None
    word_count: Optional[int] = Field(None, ge=0)


class ReportRead(_OrmBase):
    id: str
    session_id: str
    title: Optional[str] = None
    output_format: str
    full_report: Optional[str] = None
    file_path: Optional[str] = None
    word_count: Optional[int] = None
    sections: Optional[List[Dict[str, str]]] = None
    outline: Optional[List[str]] = None
    executive_summary: Optional[str] = None
    conclusion: Optional[str] = None
    created_at: datetime


# ===========================================================================
# Pagination helper
# ===========================================================================

class PaginatedResponse(BaseModel):
    """Generic paginated list response"""
    total: int
    page: int
    page_size: int
    items: List[Any]


# Forward reference resolution
ResearchSessionRead.model_rebuild()
