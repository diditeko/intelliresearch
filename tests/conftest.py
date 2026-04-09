"""
Shared pytest fixtures for unit and integration tests.

Provides:
  - In-memory SQLite async DB (per-test, clean state)
  - FastAPI async test client wired to that DB
  - Mock LLM (returns deterministic canned responses)
  - Mock retriever (returns empty doc list, no Qdrant required)
  - Mock orchestrator (skips the full 5-agent pipeline)
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import AsyncGenerator
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from sqlalchemy.pool import StaticPool

from src.db.models import Base
from api.dependencies import get_db


# ---------------------------------------------------------------------------
# Event loop
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def event_loop():
    """Single event loop for the whole test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


# ---------------------------------------------------------------------------
# In-memory SQLite database
# ---------------------------------------------------------------------------

# StaticPool ensures every connection to ":memory:" reuses the SAME database,
# so tables created in setup are visible to connections made inside routes.
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture(scope="function")
async def db_engine():
    engine = create_async_engine(
        TEST_DB_URL,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    """Yield a fresh AsyncSession; rolls back after every test."""
    factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with factory() as session:
        yield session
        await session.rollback()


# ---------------------------------------------------------------------------
# Mock helpers
# ---------------------------------------------------------------------------

def make_llm_mock(response_text: str = "Mock LLM response") -> MagicMock:
    """Return a MagicMock that acts like a LangChain LLM."""
    llm = MagicMock()
    # .invoke() returns an AIMessage-like object
    msg = MagicMock()
    msg.content = response_text
    llm.invoke.return_value = msg
    # Support chaining: llm | parser
    chain = MagicMock()
    chain.invoke.return_value = response_text
    llm.__or__ = MagicMock(return_value=chain)
    return llm


def make_retriever_mock(docs=None) -> MagicMock:
    """Return a MagicMock HybridRetriever that returns empty docs by default."""
    retriever = MagicMock()
    retriever.retrieve_documents_only.return_value = docs or []
    retriever.retrieve_with_answer.return_value = {
        "answer": "Mock RAG answer",
        "sources": [],
        "query": "test",
    }
    return retriever


# ---------------------------------------------------------------------------
# Canned workflow result (matches persist_workflow_result expectations)
# ---------------------------------------------------------------------------

CANNED_SESSION_ID = str(uuid.uuid4())

CANNED_WORKFLOW_RESULT = {
    "query": "What is Tesla's competitive advantage?",
    "status": "completed",
    "research_results": {
        "result": {
            "query": "What is Tesla's competitive advantage?",
            "synthesis": "Tesla's main advantage is its vertical integration.",
            "key_finding": ["Strong battery tech", "Software OTA updates"],
            "confidence_score": 0.82,
            "sources": [],
            "timestamp": "2024-01-15T10:30:00",
        }
    },
    "analysis_results": {
        "result": {
            "analysis_type": "competitive_analysis",
            "patterns": ["Strong brand loyalty"],
            "trends": ["EV adoption accelerating"],
            "insights": ["Tesla leads on software"],
            "recommendations": ["Maintain R&D investment"],
            "confidence_score": 0.78,
            "timestamp": "2024-01-15T10:31:00",
        }
    },
    "fact_check_results": {
        "result": {
            "overall_accuracy": 0.76,
            "claims": [],
            "flagged_issues": [],
            "assessment": "Research is largely accurate.",
            "metadata": {"total_claims": 5, "verified_count": 4, "contradicted_count": 0},
        }
    },
    "visualizations": [],
    "report": {
        "result": {
            "title": "Tesla Competitive Advantage",
            "outline": ["Introduction", "Analysis"],
            "sections": [{"title": "Introduction", "content": "Tesla…"}],
            "executive_summary": "Tesla leads the EV market.",
            "conclusion": "Strong position.",
            "full_report": "# Tesla\n\n## Introduction\nTesla…",
            "output_format": "markdown",
            "metadata": {"word_count": 150, "num_sections": 2, "research_sources": 0},
        }
    },
    "retry_count": 0,
    "errors": [],
}


def _make_agent_mock(name: str) -> MagicMock:
    """Build a minimal agent mock whose get_status() returns a real dict."""
    agent = MagicMock()
    agent.name = f"{name.capitalize()} Agent"
    agent.role = MagicMock(value=name)
    agent.state = MagicMock(status=MagicMock(value="idle"))
    agent.current_task = None
    agent.task_count = 3
    agent.success_count = 3
    agent.get_status.return_value = {
        "name": agent.name,
        "role": name,
        "status": "idle",
        "current_task": None,
        "tasks_completed": 3,
        "success_rate": "100.0%",
    }
    return agent


def make_orchestrator_mock() -> MagicMock:
    """Mock orchestrator that returns CANNED_WORKFLOW_RESULT without running agents."""
    orch = MagicMock()
    orch.run.return_value = CANNED_WORKFLOW_RESULT
    orch.arun = AsyncMock(return_value=CANNED_WORKFLOW_RESULT)

    # Individual agent attributes used by GET /agents/{name}
    orch.research_agent = _make_agent_mock("research")
    orch.analyst_agent = _make_agent_mock("analyst")
    orch.fact_checker_agent = _make_agent_mock("fact_checker")
    orch.visualizer_agent = _make_agent_mock("visualizer")
    orch.writer_agent = _make_agent_mock("writer")

    # get_agent_statuses() used by GET /agents
    orch.get_agent_statuses.return_value = [
        orch.research_agent.get_status(),
        orch.analyst_agent.get_status(),
        orch.fact_checker_agent.get_status(),
        orch.visualizer_agent.get_status(),
        orch.writer_agent.get_status(),
    ]
    return orch


# ---------------------------------------------------------------------------
# FastAPI test client
# ---------------------------------------------------------------------------

@pytest_asyncio.fixture(scope="function")
async def api_client(db_session, db_engine):
    """
    AsyncClient wired to the FastAPI app.
    Overrides get_db to use the in-memory test DB.
    Overrides orchestrator singleton with a mock.
    """
    from api.main import app
    import api.dependencies as deps

    mock_orch = make_orchestrator_mock()

    # Patch singletons before app starts handling requests
    with (
        patch.object(deps, "_orchestrator", mock_orch),
        patch.object(deps, "_research_service", None),   # will be re-created below
        patch.object(deps, "_report_service", None),
        patch.object(deps, "_export_service", None),
    ):
        # Build real services pointing at the mock orchestrator / test DB
        from src.services.research_service import ResearchService
        from src.services.report_service import ReportService
        from src.services.export_service import ExportService
        deps._research_service = ResearchService(orchestrator=mock_orch)
        deps._report_service = ReportService()
        deps._export_service = ExportService(output_dir="/tmp/test_reports")

        # Override DB dependency — yield a fresh session per-request that
        # commits/rolls back properly. StaticPool ensures all sessions see
        # the same in-memory database (tables were created by db_engine fixture).
        factory = async_sessionmaker(db_engine, expire_on_commit=False)

        async def override_get_db():
            async with factory() as session:
                try:
                    yield session
                    await session.commit()
                except Exception:
                    await session.rollback()
                    raise

        app.dependency_overrides[get_db] = override_get_db
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client

    app.dependency_overrides.clear()
