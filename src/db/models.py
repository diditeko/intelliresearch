"""
SQLAlchemy ORM Models

Entities mirror the multi-agent workflow state defined in src/core/state_manager.py:

  ResearchSession          — top-level run container
  ├─ ResearchResult        — output of Research Agent
  ├─ AnalysisResult        — output of Analyst Agent
  ├─ FactCheckResult       — output of Fact-Checker Agent
  ├─ Visualization         — charts produced by Visualizer Agent
  └─ Report                — final report from Writer Agent

Each table uses UUID primary keys for distributed safety.
JSON columns store variable-length structured data (sources, findings, etc.)
"""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, TypeDecorator, VARCHAR

from src.db.session import Base


# ---------------------------------------------------------------------------
# Portable UUID column type (PostgreSQL native / SQLite string fallback)
# ---------------------------------------------------------------------------

class UUIDType(TypeDecorator):
    """
    Stores UUID as native uuid on PostgreSQL, as VARCHAR(36) on SQLite.
    Always returns a Python str for consistency.
    """
    impl = VARCHAR(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == "postgresql":
            return dialect.type_descriptor(PG_UUID(as_uuid=False))
        return dialect.type_descriptor(VARCHAR(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return str(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return str(value)


def _new_uuid() -> str:
    return str(uuid.uuid4())


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ResearchSession(Base):
    """
    Top-level container for a complete research workflow run.

    Created when a query is submitted; updated as agents complete.
    """
    __tablename__ = "research_sessions"

    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=_new_uuid)
    query: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="running",
        index=True,
        # Values: "running" | "completed" | "failed"
    )
    output_format: Mapped[str] = mapped_column(String(20), nullable=False, default="markdown")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # Timing
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Flexible config blob (output_format, agent flags, etc.)
    config: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    # Relationships
    research_result: Mapped["ResearchResult | None"] = relationship(
        back_populates="session", uselist=False, cascade="all, delete-orphan"
    )
    analysis_result: Mapped["AnalysisResult | None"] = relationship(
        back_populates="session", uselist=False, cascade="all, delete-orphan"
    )
    fact_check_result: Mapped["FactCheckResult | None"] = relationship(
        back_populates="session", uselist=False, cascade="all, delete-orphan"
    )
    visualizations: Mapped[list["Visualization"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )
    report: Mapped["Report | None"] = relationship(
        back_populates="session", uselist=False, cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<ResearchSession id={self.id[:8]} status={self.status} query={self.query[:40]!r}>"


class ResearchResult(Base):
    """
    Stores the output of the Research Agent for a session.

    Captures: synthesis text, key findings, source metadata, confidence.
    """
    __tablename__ = "research_results"

    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=_new_uuid)
    session_id: Mapped[str] = mapped_column(
        UUIDType, ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )

    # Core research output
    synthesis: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # JSON arrays
    key_findings: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # List[Dict] with keys: content, title, url, source_type, relevance_score
    sources: Mapped[list | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # Relationship back
    session: Mapped["ResearchSession"] = relationship(back_populates="research_result")

    def __repr__(self) -> str:
        return f"<ResearchResult session={self.session_id[:8]} confidence={self.confidence_score}>"


class AnalysisResult(Base):
    """
    Stores the output of the Analyst Agent for a session.

    Captures: patterns, trends, insights, recommendations.
    """
    __tablename__ = "analysis_results"

    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=_new_uuid)
    session_id: Mapped[str] = mapped_column(
        UUIDType, ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )

    analysis_type: Mapped[str | None] = mapped_column(String(50), nullable=True, index=True)
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)

    # JSON arrays of strings
    patterns: Mapped[list | None] = mapped_column(JSON, nullable=True)
    trends: Mapped[list | None] = mapped_column(JSON, nullable=True)
    insights: Mapped[list | None] = mapped_column(JSON, nullable=True)
    recommendations: Mapped[list | None] = mapped_column(JSON, nullable=True)

    # Full structured input_data blob (for reproducibility)
    input_data: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["ResearchSession"] = relationship(back_populates="analysis_result")

    def __repr__(self) -> str:
        return f"<AnalysisResult session={self.session_id[:8]} type={self.analysis_type}>"


class FactCheckResult(Base):
    """
    Stores the output of the Fact-Checker Agent for a session.
    """
    __tablename__ = "fact_check_results"

    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=_new_uuid)
    session_id: Mapped[str] = mapped_column(
        UUIDType, ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )

    overall_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    # "pass" | "fail" | "warning"
    verdict: Mapped[str | None] = mapped_column(String(20), nullable=True)

    # List[Dict] — each claim with verdict, confidence, explanation
    claims: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # Full assessment text
    assessment: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["ResearchSession"] = relationship(back_populates="fact_check_result")

    def __repr__(self) -> str:
        return f"<FactCheckResult session={self.session_id[:8]} accuracy={self.overall_accuracy}>"


class Visualization(Base):
    """
    Stores a single chart produced by the Visualizer Agent.

    A session can have multiple visualizations (one per dataset).
    """
    __tablename__ = "visualizations"

    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=_new_uuid)
    session_id: Mapped[str] = mapped_column(
        UUIDType, ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )

    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    # bar | line | pie | scatter | hbar | area
    chart_type: Mapped[str | None] = mapped_column(String(30), nullable=True)
    # Absolute path to the saved HTML/PNG file
    output_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    # LLM-generated narrative for this chart
    narrative: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Raw dataset used to generate (labels + values)
    dataset: Mapped[dict | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["ResearchSession"] = relationship(back_populates="visualizations")

    def __repr__(self) -> str:
        return f"<Visualization session={self.session_id[:8]} type={self.chart_type} title={self.title!r}>"


class Report(Base):
    """
    Stores the final report produced by the Writer Agent.
    """
    __tablename__ = "reports"

    id: Mapped[str] = mapped_column(UUIDType, primary_key=True, default=_new_uuid)
    session_id: Mapped[str] = mapped_column(
        UUIDType, ForeignKey("research_sessions.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )

    title: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # markdown | html | pdf | docx
    output_format: Mapped[str] = mapped_column(String(20), nullable=False, default="markdown")
    # Full report text (markdown or HTML)
    full_report: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Path on disk if exported to PDF/DOCX
    file_path: Mapped[str | None] = mapped_column(Text, nullable=True)

    word_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Structured sections [{title: ..., content: ...}]
    sections: Mapped[list | None] = mapped_column(JSON, nullable=True)
    # Outline list of strings
    outline: Mapped[list | None] = mapped_column(JSON, nullable=True)

    executive_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    conclusion: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    session: Mapped["ResearchSession"] = relationship(back_populates="report")

    def __repr__(self) -> str:
        return f"<Report session={self.session_id[:8]} format={self.output_format} words={self.word_count}>"
