"""
src/services — Business logic layer

Sits between the API layer and the core engine (orchestrator + db).
Callers (routes, CLI) only need to import from here.

Services:
  ResearchService  — run workflow, persist results, session management
  ReportService    — fetch and list reports from DB
  ExportService    — convert reports to files (md/html/pdf/docx)

Factory helpers:
  build_research_service() — wires LLMProvider → Orchestrator → ResearchService
"""

from src.services.research_service import ResearchService, build_research_service
from src.services.report_service import ReportService
from src.services.export_service import ExportService

__all__ = [
    "ResearchService",
    "ReportService",
    "ExportService",
    "build_research_service",
]
