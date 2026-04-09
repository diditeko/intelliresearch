"""
Report Routes

GET  /api/v1/reports                        — list all reports (paginated)
GET  /api/v1/reports/{session_id}           — get full report for a session
GET  /api/v1/reports/{session_id}/text      — get report as plain text
POST /api/v1/reports/{session_id}/export    — export report to file (pdf/docx/html)
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession

from api.dependencies import get_db, get_report_service, get_export_service
from api.schemas import ReportListResponse, ExportRequest
from src.services.report_service import ReportService
from src.services.export_service import ExportService

logger = logging.getLogger(__name__)
router = APIRouter()


# ---------------------------------------------------------------------------
# GET /reports
# ---------------------------------------------------------------------------

@router.get(
    "/reports",
    response_model=ReportListResponse,
    summary="List all reports",
)
async def list_reports(
    output_format: Optional[str] = Query(None, pattern="^(markdown|html|pdf|docx)$"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    service: ReportService = Depends(get_report_service),
):
    """
    List stored reports with optional format filter.
    Returns preview text (first 500 chars of executive summary).
    """
    paginated = await service.list_reports(
        db, output_format=output_format, page=page, page_size=page_size
    )
    response = service.build_reports_list_response(paginated, include_preview=True)
    return ReportListResponse(**response)


# ---------------------------------------------------------------------------
# GET /reports/{session_id}
# ---------------------------------------------------------------------------

@router.get(
    "/reports/{session_id}",
    summary="Get full report for a session",
)
async def get_report(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    service: ReportService = Depends(get_report_service),
):
    """
    Fetch the complete report for a research session.
    Includes full_report text, sections, executive summary, and conclusion.
    """
    report = await service.get_report(db, session_id)
    if report is None:
        raise HTTPException(
            status_code=404,
            detail=f"No report found for session '{session_id}'. The session may still be running.",
        )
    return report.model_dump()


# ---------------------------------------------------------------------------
# GET /reports/{session_id}/text
# ---------------------------------------------------------------------------

@router.get(
    "/reports/{session_id}/text",
    response_class=__import__("fastapi.responses", fromlist=["PlainTextResponse"]).PlainTextResponse,
    summary="Get report as plain text",
)
async def get_report_text(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    service: ReportService = Depends(get_report_service),
):
    """
    Return the raw report text (Markdown by default) as plain text.
    Useful for frontend markdown renderers.
    """
    text = await service.get_report_text(db, session_id)
    if text is None:
        raise HTTPException(
            status_code=404,
            detail=f"No report text found for session '{session_id}'.",
        )
    return text


# ---------------------------------------------------------------------------
# POST /reports/{session_id}/export
# ---------------------------------------------------------------------------

@router.post(
    "/reports/{session_id}/export",
    summary="Export report to file",
)
async def export_report(
    session_id: str,
    request: ExportRequest,
    db: AsyncSession = Depends(get_db),
    export_svc: ExportService = Depends(get_export_service),
):
    """
    Convert and export the stored report to a file.

    - `format`: `markdown` | `html` | `pdf` | `docx`
    - Returns the saved file path and a download link.

    **Note:** PDF requires `reportlab`, DOCX requires `python-docx`.
    Falls back to Markdown if libraries are not installed.
    """
    try:
        file_path = await export_svc.export(
            db=db,
            session_id=session_id,
            fmt=request.format,
            filename=request.filename,
        )
        return {
            "status": "exported",
            "session_id": session_id,
            "format": request.format,
            "file_path": file_path,
            "download_url": f"/api/v1/reports/{session_id}/download",
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Export failed for session {session_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Export failed: {e}")


# ---------------------------------------------------------------------------
# GET /reports/{session_id}/download
# ---------------------------------------------------------------------------

@router.get(
    "/reports/{session_id}/download",
    summary="Download exported report file",
)
async def download_report(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    service: ReportService = Depends(get_report_service),
):
    """
    Stream the exported report file to the client.
    Requires the report to have been previously exported via POST /export.
    """
    report = await service.get_report(db, session_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"No report for session '{session_id}'")

    if not report.file_path:
        raise HTTPException(
            status_code=404,
            detail="Report has not been exported to a file yet. Call POST /export first.",
        )

    import os
    if not os.path.exists(report.file_path):
        raise HTTPException(
            status_code=404,
            detail=f"Exported file not found on disk: {report.file_path}",
        )

    return FileResponse(
        path=report.file_path,
        filename=os.path.basename(report.file_path),
        media_type="application/octet-stream",
    )
