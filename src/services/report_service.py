"""
Report Service

Business logic for fetching, listing, and managing stored reports.
Sits between the API layer and the DB crud layer.

All methods are async and accept an AsyncSession.

Usage:
    service = ReportService()

    async with db_session() as db:
        report = await service.get_report(db, session_id="abc-123")
        reports = await service.list_reports(db, page=1, page_size=10)
"""

import logging
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from src.db import crud
from src.db.schemas import (
    ReportRead,
    PaginatedResponse,
    ResearchSessionRead,
)
from src.utils.validators import validate_uuid, validate_output_format, validate_pagination
from src.utils.text_processor import truncate

logger = logging.getLogger(__name__)


class ReportService:
    """
    Manages report retrieval and metadata queries.

    Thin service — does not write to DB directly.
    Writing is handled by ResearchService via persist_workflow_result.
    """

    # ------------------------------------------------------------------ #
    # Report queries
    # ------------------------------------------------------------------ #

    async def get_report(
        self,
        db: AsyncSession,
        session_id: str,
    ) -> Optional[ReportRead]:
        """
        Fetch the report for a given session.

        Args:
            db: Database session
            session_id: UUID of the research session

        Returns:
            ReportRead or None if the session has no report yet
        """
        validate_uuid(session_id, "session_id")
        report = await crud.get_report(db, session_id)
        if report is None:
            logger.debug(f"No report found for session {session_id[:8]}")
        return report

    async def get_report_text(
        self,
        db: AsyncSession,
        session_id: str,
    ) -> Optional[str]:
        """
        Return just the full_report text for a session.

        Args:
            db: Database session
            session_id: UUID of the research session

        Returns:
            Report text string, or None
        """
        report = await self.get_report(db, session_id)
        return report.full_report if report else None

    async def list_reports(
        self,
        db: AsyncSession,
        output_format: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse:
        """
        List all stored reports with optional format filter.

        Args:
            db: Database session
            output_format: Filter by format (markdown | html | pdf | docx)
            page: Page number (1-indexed)
            page_size: Items per page

        Returns:
            PaginatedResponse with ReportRead items
        """
        if output_format:
            validate_output_format(output_format)
        validate_pagination(page, page_size)

        total, reports = await crud.list_reports(
            db,
            output_format=output_format,
            page=page,
            page_size=page_size,
        )

        return PaginatedResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=reports,
        )

    async def get_session_detail(
        self,
        db: AsyncSession,
        session_id: str,
    ) -> Optional[ResearchSessionRead]:
        """
        Fetch a complete session with all nested agent results.

        This is the "full detail" view used by the API's GET /sessions/{id}.

        Args:
            db: Database session
            session_id: UUID string

        Returns:
            ResearchSessionRead with research_result, analysis_result,
            fact_check_result, visualizations, and report populated.
        """
        validate_uuid(session_id, "session_id")
        return await crud.get_session(db, session_id)

    # ------------------------------------------------------------------ #
    # Formatting helpers
    # ------------------------------------------------------------------ #

    def build_report_preview(
        self,
        report: ReportRead,
        max_chars: int = 500,
    ) -> dict:
        """
        Build a lightweight preview dict for list views.

        Args:
            report: Full ReportRead schema
            max_chars: Max characters from full_report for the preview

        Returns:
            Dict with id, title, format, word_count, preview, created_at
        """
        preview_text = ""
        if report.executive_summary:
            preview_text = truncate(report.executive_summary, max_chars)
        elif report.full_report:
            preview_text = truncate(report.full_report, max_chars)

        return {
            "id": report.id,
            "session_id": report.session_id,
            "title": report.title,
            "output_format": report.output_format,
            "word_count": report.word_count,
            "sections_count": len(report.sections) if report.sections else 0,
            "preview": preview_text,
            "created_at": report.created_at.isoformat(),
            "file_path": report.file_path,
        }

    def build_reports_list_response(
        self,
        paginated: PaginatedResponse,
        include_preview: bool = True,
    ) -> dict:
        """
        Transform paginated ReportRead items into an API-ready response.

        Args:
            paginated: PaginatedResponse from list_reports()
            include_preview: If True, add preview text to each item

        Returns:
            Dict ready to return from an API endpoint
        """
        items = paginated.items
        if include_preview:
            items = [self.build_report_preview(r) for r in items]

        return {
            "total": paginated.total,
            "page": paginated.page,
            "page_size": paginated.page_size,
            "items": items,
        }
