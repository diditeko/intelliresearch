"""
Integration tests for the database layer (src/db/crud.py).

Uses the in-memory SQLite fixture from conftest.
No mocking — tests actual SQL operations.
"""

from __future__ import annotations

import uuid
import pytest
import pytest_asyncio

from src.db import crud
from src.db.schemas import (
    ResearchSessionCreate,
    ResearchResultCreate,
    AnalysisResultCreate,
    FactCheckResultCreate,
    VisualizationCreate,
    ReportCreate,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _new_session_data(query: str = "What is Tesla's strategy?") -> ResearchSessionCreate:
    return ResearchSessionCreate(query=query, output_format="markdown", config={})


# ---------------------------------------------------------------------------
# ResearchSession CRUD
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestResearchSessionCRUD:
    async def test_create_session(self, db_session):
        data = _new_session_data()
        # create_session validates basic fields; use get_session (selectinload) for full object
        created = await crud.create_session(db_session, data)
        session = await crud.get_session(db_session, created.id)
        assert session.id is not None
        assert session.query == data.query
        assert session.status == "running"

    async def test_create_session_generates_uuid(self, db_session):
        s1 = await crud.create_session(db_session, _new_session_data())
        s2 = await crud.create_session(db_session, _new_session_data())
        assert s1.id != s2.id

    async def test_get_session_returns_created(self, db_session):
        created = await crud.create_session(db_session, _new_session_data())
        fetched = await crud.get_session(db_session, created.id)
        assert fetched is not None
        assert fetched.id == created.id

    async def test_get_nonexistent_returns_none(self, db_session):
        result = await crud.get_session(db_session, str(uuid.uuid4()))
        assert result is None

    async def test_list_sessions_empty(self, db_session):
        total, items = await crud.list_sessions(db_session)
        assert total == 0
        assert items == []

    async def test_list_sessions_returns_all(self, db_session):
        for i in range(3):
            await crud.create_session(db_session, _new_session_data(f"Query {i} long enough"))
        await db_session.commit()
        total, items = await crud.list_sessions(db_session)
        assert total == 3

    async def test_list_sessions_pagination(self, db_session):
        for i in range(5):
            await crud.create_session(db_session, _new_session_data(f"Query {i} with enough chars"))
        await db_session.commit()
        total, items = await crud.list_sessions(db_session, page=1, page_size=2)
        assert len(items) == 2
        assert total == 5

    async def test_list_sessions_filter_by_status(self, db_session):
        s = await crud.create_session(db_session, _new_session_data("Running query here"))
        await crud.complete_session(db_session, s.id, status="completed")
        await db_session.commit()
        await crud.create_session(db_session, _new_session_data("Another running session"))
        await db_session.commit()

        total, items = await crud.list_sessions(db_session, status="completed")
        assert total == 1
        assert items[0].status == "completed"

    async def test_delete_session(self, db_session):
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        deleted = await crud.delete_session(db_session, s.id)
        assert deleted is True
        fetched = await crud.get_session(db_session, s.id)
        assert fetched is None

    async def test_delete_nonexistent_returns_false(self, db_session):
        result = await crud.delete_session(db_session, str(uuid.uuid4()))
        assert result is False

    async def test_complete_session_updates_status(self, db_session):
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        updated = await crud.complete_session(db_session, s.id, status="completed")
        assert updated.status == "completed"
        assert updated.completed_at is not None

    async def test_complete_session_failed_status(self, db_session):
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        updated = await crud.complete_session(db_session, s.id, status="failed")
        assert updated.status == "failed"


# ---------------------------------------------------------------------------
# ResearchResult upsert
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestResearchResultCRUD:
    async def test_upsert_creates_result(self, db_session):
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        data = ResearchResultCreate(
            session_id=s.id,
            query=s.query,
            synthesis="Tesla leads EV market",
            key_finding=["Battery tech", "OTA updates"],
            confidence_score=0.82,
            sources=[],
        )
        result = await crud.upsert_research_result(db_session, data)
        assert result.session_id == s.id
        assert result.synthesis == "Tesla leads EV market"

    async def test_upsert_updates_on_second_call(self, db_session):
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        data = ResearchResultCreate(
            session_id=s.id,
            query=s.query,
            synthesis="First synthesis",
            key_finding=[],
            confidence_score=0.5,
            sources=[],
        )
        await crud.upsert_research_result(db_session, data)

        data2 = ResearchResultCreate(
            session_id=s.id,
            query=s.query,
            synthesis="Updated synthesis",
            key_finding=["new finding"],
            confidence_score=0.9,
            sources=[],
        )
        result2 = await crud.upsert_research_result(db_session, data2)
        assert result2.synthesis == "Updated synthesis"


# ---------------------------------------------------------------------------
# AnalysisResult upsert
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestAnalysisResultCRUD:
    async def test_upsert_analysis(self, db_session):
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        data = AnalysisResultCreate(
            session_id=s.id,
            analysis_type="competitive_analysis",
            patterns=["Pattern A"],
            trends=["Trend X"],
            insights=["Insight 1"],
            recommendations=["Recommendation 1"],
            confidence_score=0.75,
        )
        result = await crud.upsert_analysis_result(db_session, data)
        assert result.analysis_type == "competitive_analysis"
        assert result.confidence_score == 0.75


# ---------------------------------------------------------------------------
# FactCheckResult upsert
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestFactCheckResultCRUD:
    async def test_upsert_fact_check(self, db_session):
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        data = FactCheckResultCreate(
            session_id=s.id,
            overall_accuracy=0.72,
            claims=[{"claim": "Tesla sells EVs", "verdict": "VERIFIED"}],
            flagged_issues=[],
            assessment="Largely accurate.",
            metadata={"total_claims": 1, "verified_count": 1, "contradicted_count": 0},
        )
        result = await crud.upsert_fact_check_result(db_session, data)
        assert result.overall_accuracy == 0.72


# ---------------------------------------------------------------------------
# Visualizations bulk create
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestVisualizationsCRUD:
    async def test_create_visualizations_bulk(self, db_session):
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        charts = [
            VisualizationCreate(
                session_id=s.id,
                chart_type="bar",
                title=f"Chart {i}",
                data={"labels": ["A"], "values": [1]},
                narrative=f"Narrative {i}",
                file_path=f"/path/chart_{i}.html",
            )
            for i in range(3)
        ]
        results = await crud.create_visualizations_bulk(db_session, charts)
        assert len(results) == 3

    async def test_empty_bulk_returns_empty(self, db_session):
        results = await crud.create_visualizations_bulk(db_session, [])
        assert results == []


# ---------------------------------------------------------------------------
# persist_workflow_result
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
class TestPersistWorkflowResult:
    async def test_persist_sets_status_completed(self, db_session):
        from tests.conftest import CANNED_WORKFLOW_RESULT
        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        await crud.persist_workflow_result(db_session, s.id, CANNED_WORKFLOW_RESULT)
        await db_session.commit()
        updated = await crud.get_session(db_session, s.id)
        assert updated.status == "completed"

    async def test_persist_saves_research_result(self, db_session):
        from tests.conftest import CANNED_WORKFLOW_RESULT
        from src.db.models import ResearchResult
        from sqlalchemy import select

        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        await crud.persist_workflow_result(db_session, s.id, CANNED_WORKFLOW_RESULT)
        await db_session.commit()

        row = await db_session.execute(
            select(ResearchResult).where(ResearchResult.session_id == s.id)
        )
        rr = row.scalars().first()
        assert rr is not None
        assert rr.synthesis is not None

    async def test_persist_saves_report(self, db_session):
        from tests.conftest import CANNED_WORKFLOW_RESULT
        from src.db.models import Report
        from sqlalchemy import select

        s = await crud.create_session(db_session, _new_session_data())
        await db_session.commit()
        await crud.persist_workflow_result(db_session, s.id, CANNED_WORKFLOW_RESULT)
        await db_session.commit()

        row = await db_session.execute(
            select(Report).where(Report.session_id == s.id)
        )
        report = row.scalars().first()
        assert report is not None
        assert report.title == "Tesla Competitive Advantage"
