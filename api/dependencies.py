"""
FastAPI Dependency Injection

Provides singleton instances of heavy objects (orchestrator, services)
and per-request DB sessions via FastAPI Depends().

Usage in routes:
    from api.dependencies import get_db, get_research_service

    @router.post("/research")
    async def run(db: AsyncSession = Depends(get_db),
                  svc: ResearchService = Depends(get_research_service)):
        ...
"""

import logging
import os
import sys
from typing import AsyncGenerator, Optional

from sqlalchemy.ext.asyncio import AsyncSession

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.core.llm_provider import LLMProvider
from src.agents.orchestrator import Orchestrator
from src.orchestrator.smart_orchestrator import SmartOrchestrator
from src.services.research_service import ResearchService
from src.services.report_service import ReportService
from src.services.export_service import ExportService
from src.db.session import AsyncSessionLocal

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Singletons — initialized once at startup via init_singletons()
# ---------------------------------------------------------------------------

_llm_provider: Optional[LLMProvider] = None
_orchestrator: Optional[Orchestrator] = None
_smart_orchestrator: Optional[SmartOrchestrator] = None
_research_service: Optional[ResearchService] = None
_report_service: Optional[ReportService] = None
_export_service: Optional[ExportService] = None


async def init_singletons(output_dir: str = "data/reports") -> None:
    """
    Initialize all heavy singletons.
    Called once from the FastAPI lifespan on startup.
    """
    global _llm_provider, _orchestrator, _smart_orchestrator, \
           _research_service, _report_service, _export_service

    logger.info("Initializing application singletons...")

    # LLM Provider
    _llm_provider = LLMProvider()

    # Retriever (optional — warn but continue without RAG)
    retriever = None
    try:
        from src.Rag.retriever2 import HybridRetriever
        from src.Rag.chunking import chunking_document
        llm = _llm_provider.get_llm()
        docs = chunking_document("data/processed/*")
        retriever = HybridRetriever(llm=llm, documents=docs)
        logger.info("HybridRetriever initialized")
    except Exception as e:
        logger.warning(f"RAG retriever unavailable: {e}. Running without RAG.")

    # Orchestrator
    _orchestrator = Orchestrator(
        llm_provider=_llm_provider,
        retriever=retriever,
        output_dir=output_dir,
    )

    # SmartOrchestrator — single entry point for the WS chat route
    _smart_orchestrator = SmartOrchestrator(
        llm=_llm_provider.get_llm(),
        retriever=retriever,
        agent_orchestrator=_orchestrator,
    )

    # Services
    _research_service = ResearchService(_orchestrator)
    _report_service = ReportService()
    _export_service = ExportService(output_dir=output_dir)

    logger.info("All singletons ready")


# ---------------------------------------------------------------------------
# FastAPI dependency functions
# ---------------------------------------------------------------------------

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield an async DB session per request.
    Commits on success, rolls back on exception.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


def get_llm_provider() -> LLMProvider:
    if _llm_provider is None:
        raise RuntimeError("LLMProvider not initialized. Call init_singletons() first.")
    return _llm_provider


def get_orchestrator() -> Orchestrator:
    if _orchestrator is None:
        raise RuntimeError("Orchestrator not initialized. Call init_singletons() first.")
    return _orchestrator


def get_research_service() -> ResearchService:
    if _research_service is None:
        raise RuntimeError("ResearchService not initialized. Call init_singletons() first.")
    return _research_service


def get_report_service() -> ReportService:
    if _report_service is None:
        raise RuntimeError("ReportService not initialized. Call init_singletons() first.")
    return _report_service


def get_export_service() -> ExportService:
    if _export_service is None:
        raise RuntimeError("ExportService not initialized. Call init_singletons() first.")
    return _export_service


def get_smart_orchestrator() -> SmartOrchestrator:
    if _smart_orchestrator is None:
        raise RuntimeError("SmartOrchestrator not initialized. Call init_singletons() first.")
    return _smart_orchestrator
