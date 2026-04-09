"""
CRUD Operations for the Database Layer

All functions are async and accept an AsyncSession.
Each function maps to exactly one model/schema pair to keep things predictable.

Pattern:
  create_*  → insert, return Read schema
  get_*     → select by id / filter, return Read schema or None
  list_*    → select multiple with pagination
  update_*  → partial update via dict, return updated Read schema
  delete_*  → hard delete, return bool

Callers are responsible for session commit/rollback (handled by get_db / db_session).
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, List, Optional, Sequence


def _sanitize_json(obj: Any) -> Any:
    """
    Recursively convert non-JSON-serializable types to Python builtins.

    Handles:
      - numpy.floating / numpy.integer / numpy.ndarray  (Qdrant metadata)
      - datetime / date  (agent metadata timestamps)
      - Any other object with __dict__ is converted to its string repr
    """
    from datetime import datetime, date

    try:
        import numpy as np
        if isinstance(obj, np.floating):
            return float(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
    except ImportError:
        pass

    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, date):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_sanitize_json(v) for v in obj]
    # bytes, sets, etc. → str fallback
    if isinstance(obj, (bytes, set, frozenset)):
        return str(obj)
    return obj

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.db.models import (
    AnalysisResult,
    FactCheckResult,
    Report,
    ResearchResult,
    ResearchSession,
    Visualization,
)
from src.db.schemas import (
    AnalysisResultCreate,
    AnalysisResultRead,
    AnalysisResultUpdate,
    FactCheckResultCreate,
    FactCheckResultRead,
    FactCheckResultUpdate,
    ReportCreate,
    ReportRead,
    ReportUpdate,
    ResearchResultCreate,
    ResearchResultRead,
    ResearchResultUpdate,
    ResearchSessionCreate,
    ResearchSessionRead,
    ResearchSessionSummary,
    ResearchSessionUpdate,
    VisualizationCreate,
    VisualizationRead,
)

logger = logging.getLogger(__name__)


# ===========================================================================
# ResearchSession CRUD
# ===========================================================================

async def create_session(
    db: AsyncSession,
    data: ResearchSessionCreate,
) -> ResearchSessionRead:
    """Insert a new research session and return its full read schema."""
    session = ResearchSession(
        query=data.query,
        output_format=data.output_format,
        config=data.config,
        status="running",
    )
    db.add(session)
    await db.flush()  # get the generated id without committing
    session_id = session.id
    logger.info(f"Created ResearchSession id={session_id[:8]} query={session.query[:40]!r}")
    # Re-query with selectinload so relationships are eagerly loaded before model_validate
    result = await get_session(db, session_id)
    return result


async def get_session(
    db: AsyncSession,
    session_id: str,
) -> Optional[ResearchSessionRead]:
    """Fetch a session by id with all relationships eagerly loaded."""
    stmt = (
        select(ResearchSession)
        .where(ResearchSession.id == session_id)
        .options(
            selectinload(ResearchSession.research_result),
            selectinload(ResearchSession.analysis_result),
            selectinload(ResearchSession.fact_check_result),
            selectinload(ResearchSession.visualizations),
            selectinload(ResearchSession.report),
        )
    )
    result = await db.execute(stmt)
    row = result.scalar_one_or_none()
    if row is None:
        return None
    return ResearchSessionRead.model_validate(row)


async def list_sessions(
    db: AsyncSession,
    status: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[int, List[ResearchSessionSummary]]:
    """
    List sessions with optional status filter and pagination.

    Returns:
        (total_count, list_of_summaries)
    """
    stmt = select(ResearchSession).order_by(ResearchSession.created_at.desc())
    count_stmt = select(func.count()).select_from(ResearchSession)

    if status:
        stmt = stmt.where(ResearchSession.status == status)
        count_stmt = count_stmt.where(ResearchSession.status == status)

    # Pagination
    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size)

    total_result = await db.execute(count_stmt)
    total = total_result.scalar_one()

    rows_result = await db.execute(stmt)
    rows = rows_result.scalars().all()

    return total, [ResearchSessionSummary.model_validate(r) for r in rows]


async def update_session(
    db: AsyncSession,
    session_id: str,
    data: ResearchSessionUpdate,
) -> Optional[ResearchSessionRead]:
    """Partially update a session. Only sets non-None fields."""
    result = await db.execute(
        select(ResearchSession).where(ResearchSession.id == session_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        logger.warning(f"update_session: session {session_id[:8]} not found")
        return None

    updates = data.model_dump(exclude_none=True)
    for field, value in updates.items():
        setattr(row, field, value)

    await db.flush()
    return await get_session(db, session_id)


async def complete_session(
    db: AsyncSession,
    session_id: str,
    status: str = "completed",
    error_message: Optional[str] = None,
) -> Optional[ResearchSessionRead]:
    """Mark a session as completed or failed with a timestamp."""
    return await update_session(
        db,
        session_id,
        ResearchSessionUpdate(
            status=status,
            completed_at=datetime.now(tz=timezone.utc),
            error_message=error_message,
        ),
    )


async def delete_session(db: AsyncSession, session_id: str) -> bool:
    """Hard delete a session (cascades to all child tables)."""
    result = await db.execute(
        select(ResearchSession).where(ResearchSession.id == session_id)
    )
    row = result.scalar_one_or_none()
    if row is None:
        return False
    await db.delete(row)
    await db.flush()
    logger.info(f"Deleted ResearchSession id={session_id[:8]}")
    return True


# ===========================================================================
# ResearchResult CRUD
# ===========================================================================

async def create_research_result(
    db: AsyncSession,
    data: ResearchResultCreate,
) -> ResearchResultRead:
    row = ResearchResult(
        session_id=data.session_id,
        synthesis=data.synthesis,
        confidence_score=float(data.confidence_score) if data.confidence_score is not None else None,
        key_findings=_sanitize_json(data.key_findings),
        sources=_sanitize_json(data.sources),
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    logger.info(f"Created ResearchResult for session={data.session_id[:8]}")
    return ResearchResultRead.model_validate(row)


async def get_research_result(
    db: AsyncSession, session_id: str
) -> Optional[ResearchResultRead]:
    result = await db.execute(
        select(ResearchResult).where(ResearchResult.session_id == session_id)
    )
    row = result.scalar_one_or_none()
    return ResearchResultRead.model_validate(row) if row else None


async def upsert_research_result(
    db: AsyncSession,
    data: ResearchResultCreate,
) -> ResearchResultRead:
    """Create or overwrite the research result for a session."""
    existing = await db.execute(
        select(ResearchResult).where(ResearchResult.session_id == data.session_id)
    )
    row = existing.scalar_one_or_none()

    if row:
        for field, value in data.model_dump(exclude={"session_id"}, exclude_none=True).items():
            setattr(row, field, _sanitize_json(value))
        await db.flush()
        await db.refresh(row)
        return ResearchResultRead.model_validate(row)

    return await create_research_result(db, data)


# ===========================================================================
# AnalysisResult CRUD
# ===========================================================================

async def create_analysis_result(
    db: AsyncSession,
    data: AnalysisResultCreate,
) -> AnalysisResultRead:
    row = AnalysisResult(
        session_id=data.session_id,
        analysis_type=data.analysis_type,
        confidence_score=float(data.confidence_score) if data.confidence_score is not None else None,
        patterns=_sanitize_json(data.patterns),
        trends=_sanitize_json(data.trends),
        insights=_sanitize_json(data.insights),
        recommendations=_sanitize_json(data.recommendations),
        input_data=_sanitize_json(data.input_data),
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    logger.info(f"Created AnalysisResult for session={data.session_id[:8]}")
    return AnalysisResultRead.model_validate(row)


async def get_analysis_result(
    db: AsyncSession, session_id: str
) -> Optional[AnalysisResultRead]:
    result = await db.execute(
        select(AnalysisResult).where(AnalysisResult.session_id == session_id)
    )
    row = result.scalar_one_or_none()
    return AnalysisResultRead.model_validate(row) if row else None


async def upsert_analysis_result(
    db: AsyncSession,
    data: AnalysisResultCreate,
) -> AnalysisResultRead:
    existing = await db.execute(
        select(AnalysisResult).where(AnalysisResult.session_id == data.session_id)
    )
    row = existing.scalar_one_or_none()

    if row:
        for field, value in data.model_dump(exclude={"session_id"}, exclude_none=True).items():
            setattr(row, field, _sanitize_json(value))
        await db.flush()
        await db.refresh(row)
        return AnalysisResultRead.model_validate(row)

    return await create_analysis_result(db, data)


# ===========================================================================
# FactCheckResult CRUD
# ===========================================================================

async def create_fact_check_result(
    db: AsyncSession,
    data: FactCheckResultCreate,
) -> FactCheckResultRead:
    row = FactCheckResult(
        session_id=data.session_id,
        overall_accuracy=float(data.overall_accuracy) if data.overall_accuracy is not None else None,
        verdict=data.verdict,
        claims=_sanitize_json(data.claims),
        assessment=data.assessment,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    logger.info(f"Created FactCheckResult for session={data.session_id[:8]}")
    return FactCheckResultRead.model_validate(row)


async def get_fact_check_result(
    db: AsyncSession, session_id: str
) -> Optional[FactCheckResultRead]:
    result = await db.execute(
        select(FactCheckResult).where(FactCheckResult.session_id == session_id)
    )
    row = result.scalar_one_or_none()
    return FactCheckResultRead.model_validate(row) if row else None


async def upsert_fact_check_result(
    db: AsyncSession,
    data: FactCheckResultCreate,
) -> FactCheckResultRead:
    existing = await db.execute(
        select(FactCheckResult).where(FactCheckResult.session_id == data.session_id)
    )
    row = existing.scalar_one_or_none()

    if row:
        for field, value in data.model_dump(exclude={"session_id"}, exclude_none=True).items():
            setattr(row, field, value)
        await db.flush()
        await db.refresh(row)
        return FactCheckResultRead.model_validate(row)

    return await create_fact_check_result(db, data)


# ===========================================================================
# Visualization CRUD
# ===========================================================================

async def create_visualization(
    db: AsyncSession,
    data: VisualizationCreate,
) -> VisualizationRead:
    row = Visualization(
        session_id=data.session_id,
        title=data.title,
        chart_type=data.chart_type,
        output_path=data.output_path,
        narrative=data.narrative,
        dataset=_sanitize_json(data.dataset),
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    logger.info(f"Created Visualization '{data.title}' for session={data.session_id[:8]}")
    return VisualizationRead.model_validate(row)


async def create_visualizations_bulk(
    db: AsyncSession,
    items: List[VisualizationCreate],
) -> List[VisualizationRead]:
    """Insert multiple visualizations for a session in one call."""
    rows = [
        Visualization(
            session_id=v.session_id,
            title=v.title,
            chart_type=v.chart_type,
            output_path=v.output_path,
            narrative=v.narrative,
            dataset=v.dataset,
        )
        for v in items
    ]
    db.add_all(rows)
    await db.flush()
    for row in rows:
        await db.refresh(row)
    return [VisualizationRead.model_validate(r) for r in rows]


async def list_visualizations(
    db: AsyncSession, session_id: str
) -> List[VisualizationRead]:
    result = await db.execute(
        select(Visualization)
        .where(Visualization.session_id == session_id)
        .order_by(Visualization.created_at)
    )
    rows = result.scalars().all()
    return [VisualizationRead.model_validate(r) for r in rows]


# ===========================================================================
# Report CRUD
# ===========================================================================

async def create_report(
    db: AsyncSession,
    data: ReportCreate,
) -> ReportRead:
    row = Report(
        session_id=data.session_id,
        title=data.title,
        output_format=data.output_format,
        full_report=data.full_report,
        file_path=data.file_path,
        word_count=data.word_count,
        sections=_sanitize_json(data.sections),
        outline=_sanitize_json(data.outline),
        executive_summary=data.executive_summary,
        conclusion=data.conclusion,
    )
    db.add(row)
    await db.flush()
    await db.refresh(row)
    logger.info(
        f"Created Report for session={data.session_id[:8]} "
        f"format={data.output_format} words={data.word_count}"
    )
    return ReportRead.model_validate(row)


async def get_report(
    db: AsyncSession, session_id: str
) -> Optional[ReportRead]:
    result = await db.execute(
        select(Report).where(Report.session_id == session_id)
    )
    row = result.scalar_one_or_none()
    return ReportRead.model_validate(row) if row else None


async def update_report(
    db: AsyncSession,
    report_id: str,
    data: ReportUpdate,
) -> Optional[ReportRead]:
    result = await db.execute(select(Report).where(Report.id == report_id))
    row = result.scalar_one_or_none()
    if row is None:
        return None

    for field, value in data.model_dump(exclude_none=True).items():
        setattr(row, field, value)

    await db.flush()
    await db.refresh(row)
    return ReportRead.model_validate(row)


async def list_reports(
    db: AsyncSession,
    output_format: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[int, List[ReportRead]]:
    """List all reports with optional format filter and pagination."""
    stmt = select(Report).order_by(Report.created_at.desc())
    count_stmt = select(func.count()).select_from(Report)

    if output_format:
        stmt = stmt.where(Report.output_format == output_format)
        count_stmt = count_stmt.where(Report.output_format == output_format)

    offset = (page - 1) * page_size
    stmt = stmt.offset(offset).limit(page_size)

    total_result = await db.execute(count_stmt)
    total = total_result.scalar_one()

    rows_result = await db.execute(stmt)
    rows = rows_result.scalars().all()

    return total, [ReportRead.model_validate(r) for r in rows]


# ===========================================================================
# Workflow persistence helper
# ===========================================================================

async def persist_workflow_result(
    db: AsyncSession,
    session_id: str,
    workflow_state: dict,
) -> None:
    """
    Convenience function called by the Orchestrator after a workflow run.

    Reads the final LangGraph state dict and persists all agent outputs
    to their respective tables in one shot.

    Args:
        db: Active async session
        session_id: Pre-created ResearchSession id
        workflow_state: The dict returned by workflow.invoke()
    """

    # ---- Research Result ----
    research = workflow_state.get("research_results", {})
    r_result = research.get("result", {}) if isinstance(research, dict) else {}
    if isinstance(r_result, dict) and r_result:
        await upsert_research_result(
            db,
            ResearchResultCreate(
                session_id=session_id,
                synthesis=r_result.get("synthesis"),
                confidence_score=r_result.get("confidence_score"),
                key_findings=r_result.get("key_finding") or r_result.get("key_findings"),
                sources=r_result.get("sources"),
            ),
        )

    # ---- Analysis Result ----
    analysis = workflow_state.get("analysis_results", {})
    a_result = analysis.get("result", {}) if isinstance(analysis, dict) else {}
    if isinstance(a_result, dict) and a_result:
        await upsert_analysis_result(
            db,
            AnalysisResultCreate(
                session_id=session_id,
                analysis_type=a_result.get("analysis_type"),
                confidence_score=a_result.get("confidence_score"),
                patterns=a_result.get("patterns"),
                trends=a_result.get("trends"),
                insights=a_result.get("insights"),
                recommendations=a_result.get("recommendations"),
                input_data=a_result.get("input_data"),
            ),
        )

    # ---- Fact Check Result ----
    fc = workflow_state.get("fact_check_results", {})
    fc_result = fc.get("result", {}) if isinstance(fc, dict) else {}
    if isinstance(fc_result, dict) and fc_result:
        accuracy = fc_result.get("overall_accuracy")
        verdict = (
            "pass" if accuracy and accuracy >= 0.2
            else "fail" if accuracy is not None
            else None
        )
        await upsert_fact_check_result(
            db,
            FactCheckResultCreate(
                session_id=session_id,
                overall_accuracy=accuracy,
                verdict=verdict,
                claims=fc_result.get("claims"),
                assessment=fc_result.get("assessment"),
            ),
        )

    # ---- Visualizations ----
    viz_list = workflow_state.get("visualizations", [])
    if viz_list:
        viz_items = []
        for viz_wrapper in viz_list:
            viz_result = viz_wrapper.get("result", {}) if isinstance(viz_wrapper, dict) else {}
            for chart in (viz_result.get("charts", []) if isinstance(viz_result, dict) else []):
                viz_items.append(
                    VisualizationCreate(
                        session_id=session_id,
                        title=chart.get("title"),
                        chart_type=chart.get("chart_type"),
                        output_path=chart.get("path"),
                        narrative=None,
                        dataset=chart.get("data"),
                    )
                )
            # narratives parallel the charts
            narratives = viz_result.get("narratives", []) if isinstance(viz_result, dict) else []
            for i, narrative in enumerate(narratives):
                if i < len(viz_items):
                    viz_items[i].narrative = narrative

        if viz_items:
            await create_visualizations_bulk(db, viz_items)

    # ---- Report ----
    report = workflow_state.get("report", {})
    rep_result = report.get("result", {}) if isinstance(report, dict) else {}
    if isinstance(rep_result, dict) and rep_result:
        full_report = rep_result.get("full_report", "")
        await create_report(
            db,
            ReportCreate(
                session_id=session_id,
                title=rep_result.get("title"),
                output_format=rep_result.get("output_format", "markdown"),
                full_report=full_report,
                word_count=len(full_report.split()) if full_report else 0,
                sections=rep_result.get("sections"),
                outline=rep_result.get("outline"),
                executive_summary=rep_result.get("executive_summary"),
                conclusion=rep_result.get("conclusion"),
            ),
        )

    # ---- Mark session complete ----
    status = workflow_state.get("status", "completed")
    errors = workflow_state.get("errors", [])
    await complete_session(
        db,
        session_id,
        status=status if status in ("completed", "failed") else "completed",
        error_message="; ".join(errors) if errors else None,
    )

    logger.info(f"Persisted full workflow result for session={session_id[:8]}")
