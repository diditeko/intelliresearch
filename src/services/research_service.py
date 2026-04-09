"""
Research Service

The central business-logic layer between the API and the Orchestrator + DB.
This is the only place that knows about both layers simultaneously.

Responsibilities:
  1. Validate input
  2. Create a ResearchSession record before the workflow runs
  3. Run the LangGraph workflow (sync or async)
  4. Persist all agent outputs via persist_workflow_result()
  5. Return clean Pydantic schemas to callers (API/CLI)

Usage:
    service = ResearchService(orchestrator)

    # Full async workflow (FastAPI endpoint)
    async with db_session() as db:
        result = await service.run_research(db, query="Tesla strategy", output_format="markdown")

    # CLI (sync wrapper)
    result = service.run_research_sync(db, query="Tesla strategy")
"""

import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional, List

from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.orchestrator import Orchestrator
from src.core.llm_provider import LLMProvider
from src.db import crud
from src.db.schemas import (
    ResearchSessionCreate,
    ResearchSessionRead,
    ResearchSessionSummary,
    ResearchSessionUpdate,
    PaginatedResponse,
)
from src.db.crud import persist_workflow_result
from src.utils.validators import validate_query, validate_output_format
from src.utils.date_utils import now_utc, elapsed_human

logger = logging.getLogger(__name__)


class ResearchService:
    """
    Orchestrates a full research workflow run with database persistence.

    Inject this into FastAPI routes via dependency injection,
    or use directly in CLI / scripts.
    """

    def __init__(self, orchestrator: Orchestrator):
        """
        Args:
            orchestrator: Configured Orchestrator instance (holds all 5 agents)
        """
        self.orchestrator = orchestrator
        logger.info("ResearchService initialized")

    # ------------------------------------------------------------------ #
    # PRIMARY: Run full workflow
    # ------------------------------------------------------------------ #

    async def run_research(
        self,
        db: AsyncSession,
        query: str,
        output_format: str = "markdown",
        config: Optional[dict] = None,
    ) -> ResearchSessionRead:
        """
        Execute the full multi-agent research workflow and persist results.

        Flow:
          1. Validate inputs
          2. Create ResearchSession in DB (status=running)
          3. Run workflow via orchestrator.arun()
          4. Persist all agent results to DB
          5. Return complete session with nested results

        Args:
            db: Active async database session
            query: Research query or question
            output_format: One of markdown | html | pdf | docx
            config: Optional workflow config overrides

        Returns:
            ResearchSessionRead with all nested agent results populated

        Raises:
            ValueError: On invalid input
        """
        # 1 — Validate
        validate_query(query)
        validate_output_format(output_format)

        # 2 — Create session record
        session_schema = await crud.create_session(
            db,
            ResearchSessionCreate(
                query=query,
                output_format=output_format,
                config=config or {},
            ),
        )
        session_id = session_schema.id
        start_time = now_utc()
        logger.info(f"ResearchService: started session {session_id[:8]} — '{query[:60]}'")

        try:
            # 3 — Run workflow (async)
            workflow_config = {**(config or {}), "output_format": output_format}
            workflow_state = await self.orchestrator.arun(query, config=workflow_config)

            elapsed = elapsed_human(start_time)
            logger.info(f"ResearchService: workflow completed in {elapsed} for session {session_id[:8]}")

            # 4 — Persist all results
            await persist_workflow_result(db, session_id, workflow_state)

        except Exception as e:
            logger.error(f"ResearchService: workflow failed for session {session_id[:8]}: {e}")
            await crud.complete_session(db, session_id, status="failed", error_message=str(e))
            raise

        # 5 — Return full session with all nested data
        full_session = await crud.get_session(db, session_id)
        return full_session

    def run_research_sync(
        self,
        db: AsyncSession,
        query: str,
        output_format: str = "markdown",
        config: Optional[dict] = None,
    ) -> ResearchSessionRead:
        """
        Synchronous wrapper around run_research for CLI / scripts.

        Creates its own event loop if one isn't running.
        """
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Already in an async context (e.g. Jupyter)
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(
                        asyncio.run,
                        self.run_research(db, query, output_format, config),
                    )
                    return future.result()
            else:
                return loop.run_until_complete(
                    self.run_research(db, query, output_format, config)
                )
        except RuntimeError:
            return asyncio.run(
                self.run_research(db, query, output_format, config)
            )

    # ------------------------------------------------------------------ #
    # Single-agent runs (for debugging / CLI --agent flag)
    # ------------------------------------------------------------------ #

    async def run_single_agent(
        self,
        agent_name: str,
        query: str,
        context: Optional[dict] = None,
    ) -> dict:
        """
        Run a single agent without DB persistence.
        Used by main.py --agent flag.

        Args:
            agent_name: research | analyst | writer | fact_checker | visualizer
            query: Task / query string
            context: Optional context dict

        Returns:
            Raw agent result dict
        """
        validate_query(query)
        logger.info(f"ResearchService: running single agent '{agent_name}' for '{query[:60]}'")
        return self.orchestrator.run_single_agent(agent_name, query, context=context)

    # ------------------------------------------------------------------ #
    # Session queries
    # ------------------------------------------------------------------ #

    async def get_session(
        self,
        db: AsyncSession,
        session_id: str,
        full: bool = True,
    ) -> Optional[ResearchSessionRead]:
        """
        Fetch a session by ID.

        Args:
            db: Database session
            session_id: UUID string
            full: If True, eagerly load all child tables

        Returns:
            ResearchSessionRead or None if not found
        """
        return await crud.get_session(db, session_id)

    async def list_sessions(
        self,
        db: AsyncSession,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> PaginatedResponse:
        """
        List research sessions with optional status filter.

        Args:
            db: Database session
            status: Filter by status (running | completed | failed)
            page: Page number (1-indexed)
            page_size: Items per page

        Returns:
            PaginatedResponse with ResearchSessionSummary items
        """
        total, summaries = await crud.list_sessions(
            db, status=status, page=page, page_size=page_size
        )
        return PaginatedResponse(
            total=total,
            page=page,
            page_size=page_size,
            items=summaries,
        )

    async def delete_session(self, db: AsyncSession, session_id: str) -> bool:
        """
        Delete a session and all its child records.

        Returns:
            True if deleted, False if not found
        """
        return await crud.delete_session(db, session_id)

    async def retry_session(
        self,
        db: AsyncSession,
        session_id: str,
    ) -> ResearchSessionRead:
        """
        Re-run a failed session with the same query and config.

        Args:
            db: Database session
            session_id: UUID of the failed session to retry

        Returns:
            New ResearchSessionRead (a fresh session, not mutating the old one)
        """
        original = await crud.get_session(db, session_id)
        if original is None:
            raise ValueError(f"Session {session_id} not found")

        if original.status == "running":
            raise ValueError(f"Session {session_id} is still running — cannot retry")

        logger.info(f"ResearchService: retrying session {session_id[:8]}")
        return await self.run_research(
            db,
            query=original.query,
            output_format=original.output_format,
            config=original.config,
        )


# ------------------------------------------------------------------ #
# Factory helper
# ------------------------------------------------------------------ #

def build_research_service(
    llm_provider: Optional[LLMProvider] = None,
    retriever=None,
    web_search_tool=None,
    output_dir: str = "data/reports",
    config: Optional[dict] = None,
) -> ResearchService:
    """
    Factory: builds LLMProvider → Orchestrator → ResearchService.

    Args:
        llm_provider: Optional pre-built provider (auto-created if None)
        retriever: Optional HybridRetriever for RAG
        web_search_tool: Optional web search tool
        output_dir: Report output directory
        config: Orchestrator config overrides

    Returns:
        Configured ResearchService
    """
    if llm_provider is None:
        llm_provider = LLMProvider()

    orchestrator = Orchestrator(
        llm_provider=llm_provider,
        retriever=retriever,
        web_search_tool=web_search_tool,
        output_dir=output_dir,
        config=config or {},
    )

    return ResearchService(orchestrator)
