"""
Export Service

Handles converting stored reports from the database into files on disk.
Supports: Markdown (.md), HTML (.html), PDF (.pdf), DOCX (.docx)

PDF uses reportlab, DOCX uses python-docx — both gracefully fall back
to Markdown if the library is not installed.

Usage:
    service = ExportService(output_dir="data/reports")

    async with db_session() as db:
        path = await service.export(db, session_id="abc-123", fmt="pdf")
        print(f"Report saved to: {path}")
"""

import logging
from pathlib import Path
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from src.db import crud
from src.db.schemas import ReportRead
from src.utils.file_handler import ensure_dir, save_report
from src.utils.validators import validate_uuid, validate_output_format
from src.utils.date_utils import now_utc

logger = logging.getLogger(__name__)


class ExportService:
    """
    Converts reports stored in the DB to files on disk.

    Conversion pipeline per format:
      markdown → write as-is (.md)
      html     → convert via markdown library (.html)
      pdf      → convert via reportlab (.pdf)
      docx     → convert via python-docx (.docx)
    """

    def __init__(self, output_dir: str = "data/reports"):
        self.output_dir = output_dir
        ensure_dir(output_dir)
        logger.info(f"ExportService initialized (output_dir={output_dir})")

    # ------------------------------------------------------------------ #
    # Primary export method
    # ------------------------------------------------------------------ #

    async def export(
        self,
        db: AsyncSession,
        session_id: str,
        fmt: str = "markdown",
        filename: Optional[str] = None,
    ) -> str:
        """
        Fetch report from DB and export to file.

        Args:
            db: Active database session
            session_id: UUID of the research session
            fmt: Output format: markdown | html | pdf | docx
            filename: Base filename stem (auto-generated if None)

        Returns:
            Absolute path to the exported file

        Raises:
            ValueError: If session/report not found or invalid format
        """
        validate_uuid(session_id, "session_id")
        validate_output_format(fmt)

        # Fetch report from DB
        report = await crud.get_report(db, session_id)
        if report is None:
            raise ValueError(f"No report found for session {session_id}. Run research first.")

        content = report.full_report or ""
        if not content:
            raise ValueError(f"Report for session {session_id} has no content.")

        # Build a meaningful default filename
        if filename is None:
            filename = self._build_filename(report, session_id)

        # Convert and save
        output_path = self._convert_and_save(content, fmt, filename, report)

        # Update file_path in DB
        await crud.update_report(
            db,
            report_id=report.id,
            data=__import__("src.db.schemas", fromlist=["ReportUpdate"]).ReportUpdate(
                file_path=output_path
            ),
        )

        logger.info(f"ExportService: exported session {session_id[:8]} → {output_path}")
        return output_path

    async def export_raw(
        self,
        content: str,
        fmt: str,
        filename: str,
    ) -> str:
        """
        Export raw markdown content to a file (no DB lookup).

        Useful for one-off exports from main.py CLI.

        Args:
            content: Markdown text
            fmt: Target format
            filename: Base filename stem

        Returns:
            Absolute path to saved file
        """
        validate_output_format(fmt)
        return self._convert_and_save(content, fmt, filename, report=None)

    # ------------------------------------------------------------------ #
    # Format converters
    # ------------------------------------------------------------------ #

    def _convert_and_save(
        self,
        markdown_content: str,
        fmt: str,
        filename: str,
        report: Optional[ReportRead],
    ) -> str:
        """Dispatch to the correct converter and save."""
        if fmt == "markdown":
            return save_report(
                markdown_content, self.output_dir, fmt, filename
            )
        elif fmt == "html":
            html = self._to_html(markdown_content)
            return save_report(html, self.output_dir, "html", filename)
        elif fmt == "pdf":
            return self._to_pdf(markdown_content, filename)
        elif fmt == "docx":
            return self._to_docx(markdown_content, filename)
        else:
            # Fallback: save as markdown
            return save_report(markdown_content, self.output_dir, "markdown", filename)

    def _to_html(self, markdown_content: str) -> str:
        """Convert markdown to styled HTML."""
        try:
            import markdown as md_lib
            html_body = md_lib.markdown(
                markdown_content,
                extensions=["tables", "fenced_code", "nl2br"],
            )
        except ImportError:
            logger.warning("markdown library not installed — wrapping in plain HTML")
            html_body = f"<pre>{markdown_content}</pre>"

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>IntelliResearch Report</title>
  <style>
    body {{
      font-family: Georgia, 'Times New Roman', serif;
      max-width: 860px;
      margin: 0 auto;
      padding: 2.5em 2em;
      line-height: 1.7;
      color: #2c2c2c;
      background: #fafafa;
    }}
    h1 {{ color: #1a1a2e; border-bottom: 3px solid #3498db; padding-bottom: 0.4em; }}
    h2 {{ color: #16213e; border-bottom: 1px solid #ddd; padding-bottom: 0.2em; margin-top: 2em; }}
    h3 {{ color: #0f3460; }}
    hr  {{ border: none; border-top: 1px solid #e0e0e0; margin: 2em 0; }}
    blockquote {{
      border-left: 4px solid #3498db;
      margin: 1em 0;
      padding: 0.5em 1em;
      background: #f0f4f8;
      border-radius: 0 4px 4px 0;
    }}
    table {{ border-collapse: collapse; width: 100%; margin: 1em 0; }}
    th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
    th {{ background: #3498db; color: white; }}
    tr:nth-child(even) {{ background: #f5f5f5; }}
    code {{ background: #f4f4f4; padding: 2px 5px; border-radius: 3px; font-size: 0.9em; }}
    pre  {{ background: #2d2d2d; color: #f8f8f2; padding: 1em; border-radius: 6px; overflow-x: auto; }}
    .footer {{ margin-top: 3em; color: #888; font-size: 0.85em; text-align: center; }}
  </style>
</head>
<body>
{html_body}
<div class="footer">Generated by IntelliResearch AI Platform</div>
</body>
</html>"""

    def _to_pdf(self, markdown_content: str, filename: str) -> str:
        """Convert markdown to PDF using reportlab."""
        output_path = str(Path(self.output_dir) / f"{filename}.pdf")
        ensure_dir(self.output_dir)

        try:
            from reportlab.lib.pagesizes import letter
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.lib.units import inch
            from reportlab.lib import colors
            from reportlab.platypus import (
                SimpleDocTemplate, Paragraph, Spacer, HRFlowable
            )

            doc = SimpleDocTemplate(
                output_path,
                pagesize=letter,
                rightMargin=inch,
                leftMargin=inch,
                topMargin=inch,
                bottomMargin=inch,
            )
            styles = getSampleStyleSheet()

            # Custom styles
            styles.add(ParagraphStyle(
                "CustomTitle",
                parent=styles["Title"],
                fontSize=20,
                textColor=colors.HexColor("#1a1a2e"),
                spaceAfter=16,
            ))
            styles.add(ParagraphStyle(
                "CustomH2",
                parent=styles["Heading2"],
                fontSize=14,
                textColor=colors.HexColor("#16213e"),
                spaceBefore=14,
                spaceAfter=6,
            ))
            styles.add(ParagraphStyle(
                "CustomBody",
                parent=styles["Normal"],
                fontSize=10,
                leading=15,
                spaceAfter=6,
            ))
            styles.add(ParagraphStyle(
                "BulletItem",
                parent=styles["Normal"],
                fontSize=10,
                leftIndent=20,
                bulletIndent=10,
                spaceAfter=4,
            ))

            story = []
            for line in markdown_content.split("\n"):
                stripped = line.strip()
                if not stripped:
                    story.append(Spacer(1, 6))
                    continue

                if stripped.startswith("# "):
                    story.append(Paragraph(stripped[2:], styles["CustomTitle"]))
                elif stripped.startswith("## "):
                    story.append(Paragraph(stripped[3:], styles["CustomH2"]))
                elif stripped.startswith("### "):
                    story.append(Paragraph(stripped[4:], styles["Heading3"]))
                elif stripped.startswith("---"):
                    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.lightgrey))
                    story.append(Spacer(1, 6))
                elif stripped.startswith("- ") or stripped.startswith("* "):
                    story.append(Paragraph(f"• {stripped[2:]}", styles["BulletItem"]))
                elif stripped.startswith("*Generated"):
                    story.append(Paragraph(stripped, styles["Italic"]))
                else:
                    # Escape XML-unsafe chars for reportlab
                    safe_line = stripped.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
                    story.append(Paragraph(safe_line, styles["CustomBody"]))

            doc.build(story)
            logger.info(f"PDF exported: {output_path}")
            return output_path

        except ImportError:
            logger.warning("reportlab not installed. Falling back to Markdown.")
            return save_report(markdown_content, self.output_dir, "markdown", filename)
        except Exception as e:
            logger.error(f"PDF generation failed: {e}")
            return save_report(markdown_content, self.output_dir, "markdown", filename)

    def _to_docx(self, markdown_content: str, filename: str) -> str:
        """Convert markdown to DOCX using python-docx."""
        output_path = str(Path(self.output_dir) / f"{filename}.docx")
        ensure_dir(self.output_dir)

        try:
            from docx import Document
            from docx.shared import Pt, RGBColor
            from docx.enum.text import WD_ALIGN_PARAGRAPH

            doc = Document()

            # Set default font
            style = doc.styles["Normal"]
            font = style.font
            font.name = "Calibri"
            font.size = Pt(11)

            for line in markdown_content.split("\n"):
                stripped = line.strip()
                if not stripped:
                    doc.add_paragraph()
                    continue

                if stripped.startswith("# "):
                    p = doc.add_heading(stripped[2:], level=1)
                    p.runs[0].font.color.rgb = RGBColor(0x1a, 0x1a, 0x2e)

                elif stripped.startswith("## "):
                    p = doc.add_heading(stripped[3:], level=2)
                    p.runs[0].font.color.rgb = RGBColor(0x16, 0x21, 0x3e)

                elif stripped.startswith("### "):
                    doc.add_heading(stripped[4:], level=3)

                elif stripped.startswith("---"):
                    doc.add_page_break()

                elif stripped.startswith("- ") or stripped.startswith("* "):
                    doc.add_paragraph(stripped[2:], style="List Bullet")

                elif stripped.startswith("*Generated") or stripped.startswith("*Report"):
                    p = doc.add_paragraph(stripped.strip("*"))
                    p.runs[0].italic = True

                else:
                    doc.add_paragraph(stripped)

            doc.save(output_path)
            logger.info(f"DOCX exported: {output_path}")
            return output_path

        except ImportError:
            logger.warning("python-docx not installed. Falling back to Markdown.")
            return save_report(markdown_content, self.output_dir, "markdown", filename)
        except Exception as e:
            logger.error(f"DOCX generation failed: {e}")
            return save_report(markdown_content, self.output_dir, "markdown", filename)

    # ------------------------------------------------------------------ #
    # Helpers
    # ------------------------------------------------------------------ #

    def _build_filename(self, report: ReportRead, session_id: str) -> str:
        """Build a clean filename from the report title."""
        ts = now_utc().strftime("%Y%m%d_%H%M%S")
        sid = session_id[:8]

        if report.title:
            # Sanitize title for filename
            safe_title = "".join(
                c if c.isalnum() or c in (" ", "-", "_") else ""
                for c in report.title
            ).strip().replace(" ", "_")[:40]
            return f"{safe_title}_{sid}_{ts}"

        return f"report_{sid}_{ts}"
