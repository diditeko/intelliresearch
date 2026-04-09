"""
src/db — Database layer

Exports:
  session  : engine, AsyncSessionLocal, Base, get_db, db_session, create_all_tables
  models   : ORM model classes
  schemas  : Pydantic Read/Create/Update schemas
  crud     : all CRUD functions + persist_workflow_result
"""

from src.db.session import (
    Base,
    AsyncSessionLocal,
    engine,
    get_db,
    db_session,
    create_all_tables,
    drop_all_tables,
)

from src.db.models import (
    ResearchSession,
    ResearchResult,
    AnalysisResult,
    FactCheckResult,
    Visualization,
    Report,
)

from src.db.schemas import (
    ResearchSessionCreate,
    ResearchSessionRead,
    ResearchSessionSummary,
    ResearchSessionUpdate,
    ResearchResultCreate,
    ResearchResultRead,
    AnalysisResultCreate,
    AnalysisResultRead,
    FactCheckResultCreate,
    FactCheckResultRead,
    VisualizationCreate,
    VisualizationRead,
    ReportCreate,
    ReportRead,
    ReportUpdate,
    PaginatedResponse,
)

from src.db import crud

__all__ = [
    # Session / engine
    "Base", "AsyncSessionLocal", "engine",
    "get_db", "db_session",
    "create_all_tables", "drop_all_tables",
    # Models
    "ResearchSession", "ResearchResult", "AnalysisResult",
    "FactCheckResult", "Visualization", "Report",
    # Schemas
    "ResearchSessionCreate", "ResearchSessionRead", "ResearchSessionSummary", "ResearchSessionUpdate",
    "ResearchResultCreate", "ResearchResultRead",
    "AnalysisResultCreate", "AnalysisResultRead",
    "FactCheckResultCreate", "FactCheckResultRead",
    "VisualizationCreate", "VisualizationRead",
    "ReportCreate", "ReportRead", "ReportUpdate",
    "PaginatedResponse",
    # CRUD module
    "crud",
]
