"""
Integration tests for the FastAPI layer.

Uses:
- httpx.AsyncClient with ASGITransport (no real network)
- In-memory SQLite (clean per test via conftest.db_session)
- Mock orchestrator (no LLM calls)

Covers every route group: health, research, reports, agents, documents.
"""

from __future__ import annotations

import io
import uuid
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio

from tests.conftest import CANNED_WORKFLOW_RESULT


# ─────────────────────────────────────────────────────────────────────────────
# Health
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestHealthRoutes:
    async def test_ping_returns_200(self, api_client):
        r = await api_client.get("/api/v1/health/ping")
        assert r.status_code == 200

    async def test_ping_has_status_ok(self, api_client):
        r = await api_client.get("/api/v1/health/ping")
        assert r.json()["status"] == "ok"

    async def test_ping_has_timestamp(self, api_client):
        r = await api_client.get("/api/v1/health/ping")
        assert "timestamp" in r.json()

    async def test_health_returns_200(self, api_client):
        r = await api_client.get("/api/v1/health")
        assert r.status_code == 200

    async def test_health_has_components(self, api_client):
        r = await api_client.get("/api/v1/health")
        body = r.json()
        assert "components" in body
        assert isinstance(body["components"], list)

    async def test_health_has_version(self, api_client):
        r = await api_client.get("/api/v1/health")
        assert "version" in r.json()


# ─────────────────────────────────────────────────────────────────────────────
# Research — POST /research
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestResearchPost:
    async def test_returns_201(self, api_client):
        r = await api_client.post(
            "/api/v1/research",
            json={"query": "What is Tesla's competitive advantage?"}
        )
        assert r.status_code == 201

    async def test_response_has_id(self, api_client):
        r = await api_client.post(
            "/api/v1/research",
            json={"query": "Analyze Apple supply chain strategy"}
        )
        assert "id" in r.json()

    async def test_response_has_status(self, api_client):
        r = await api_client.post(
            "/api/v1/research",
            json={"query": "Tesla market analysis 2024"}
        )
        body = r.json()
        assert "status" in body
        assert body["status"] in ("completed", "running", "failed")

    async def test_query_too_short_returns_422(self, api_client):
        r = await api_client.post("/api/v1/research", json={"query": "hi"})
        assert r.status_code == 422

    async def test_empty_query_returns_422_or_400(self, api_client):
        r = await api_client.post("/api/v1/research", json={"query": ""})
        assert r.status_code in (400, 422)

    async def test_missing_query_returns_422(self, api_client):
        r = await api_client.post("/api/v1/research", json={})
        assert r.status_code == 422

    async def test_query_with_format(self, api_client):
        r = await api_client.post(
            "/api/v1/research",
            json={"query": "Tesla revenue trends", "output_format": "html"}
        )
        assert r.status_code == 201

    async def test_invalid_format_returns_400_or_422(self, api_client):
        r = await api_client.post(
            "/api/v1/research",
            json={"query": "Tesla revenue trends", "output_format": "excel"}
        )
        assert r.status_code in (400, 422)


# ─────────────────────────────────────────────────────────────────────────────
# Research — GET /research/sessions
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestResearchSessionsList:
    async def _create_session(self, api_client, query="Tesla strategy analysis"):
        r = await api_client.post("/api/v1/research", json={"query": query})
        assert r.status_code == 201
        return r.json()

    async def test_list_returns_200(self, api_client):
        r = await api_client.get("/api/v1/research/sessions")
        assert r.status_code == 200

    async def test_list_has_pagination_keys(self, api_client):
        r = await api_client.get("/api/v1/research/sessions")
        body = r.json()
        assert "total" in body
        assert "page" in body
        assert "page_size" in body
        assert "items" in body

    async def test_list_items_include_created_session(self, api_client):
        await self._create_session(api_client)
        r = await api_client.get("/api/v1/research/sessions")
        body = r.json()
        assert body["total"] >= 1

    async def test_filter_by_status_completed(self, api_client):
        await self._create_session(api_client, query="Apple competitive landscape analysis")
        r = await api_client.get("/api/v1/research/sessions?status=completed")
        assert r.status_code == 200
        body = r.json()
        for item in body["items"]:
            assert item["status"] == "completed"

    async def test_pagination_page_size(self, api_client):
        r = await api_client.get("/api/v1/research/sessions?page=1&page_size=5")
        assert r.status_code == 200
        body = r.json()
        assert body["page_size"] == 5
        assert len(body["items"]) <= 5


# ─────────────────────────────────────────────────────────────────────────────
# Research — GET/DELETE /research/sessions/{id}
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestResearchSessionDetail:
    async def _create(self, api_client):
        r = await api_client.post(
            "/api/v1/research",
            json={"query": "Amazon AWS market position analysis"}
        )
        return r.json()["id"]

    async def test_get_session_200(self, api_client):
        sid = await self._create(api_client)
        r = await api_client.get(f"/api/v1/research/sessions/{sid}")
        assert r.status_code == 200

    async def test_get_session_has_id(self, api_client):
        sid = await self._create(api_client)
        r = await api_client.get(f"/api/v1/research/sessions/{sid}")
        assert r.json()["id"] == sid

    async def test_get_nonexistent_returns_404(self, api_client):
        fake_id = str(uuid.uuid4())
        r = await api_client.get(f"/api/v1/research/sessions/{fake_id}")
        assert r.status_code == 404

    async def test_delete_session_204(self, api_client):
        sid = await self._create(api_client)
        r = await api_client.delete(f"/api/v1/research/sessions/{sid}")
        assert r.status_code == 204

    async def test_deleted_session_not_found(self, api_client):
        sid = await self._create(api_client)
        await api_client.delete(f"/api/v1/research/sessions/{sid}")
        r = await api_client.get(f"/api/v1/research/sessions/{sid}")
        assert r.status_code == 404

    async def test_delete_nonexistent_returns_404(self, api_client):
        fake_id = str(uuid.uuid4())
        r = await api_client.delete(f"/api/v1/research/sessions/{fake_id}")
        assert r.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# Research — retry
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestResearchRetry:
    async def test_retry_creates_new_session(self, api_client):
        r = await api_client.post(
            "/api/v1/research",
            json={"query": "Google cloud strategy market share"}
        )
        original_id = r.json()["id"]

        r2 = await api_client.post(f"/api/v1/research/sessions/{original_id}/retry")
        assert r2.status_code == 201
        assert r2.json()["id"] != original_id

    async def test_retry_nonexistent_returns_400_or_404(self, api_client):
        fake_id = str(uuid.uuid4())
        r = await api_client.post(f"/api/v1/research/sessions/{fake_id}/retry")
        assert r.status_code in (400, 404)


# ─────────────────────────────────────────────────────────────────────────────
# Reports
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestReportsRoutes:
    async def _create_session(self, api_client):
        r = await api_client.post(
            "/api/v1/research",
            json={"query": "Microsoft Azure competitive strategy"}
        )
        return r.json()["id"]

    async def test_list_reports_200(self, api_client):
        r = await api_client.get("/api/v1/reports")
        assert r.status_code == 200

    async def test_list_reports_has_items(self, api_client):
        r = await api_client.get("/api/v1/reports")
        body = r.json()
        assert "items" in body
        assert "total" in body

    async def test_get_report_by_session(self, api_client):
        sid = await self._create_session(api_client)
        r = await api_client.get(f"/api/v1/reports/{sid}")
        # Either 200 (report found) or 404 (not persisted in test)
        assert r.status_code in (200, 404)

    async def test_get_report_text(self, api_client):
        sid = await self._create_session(api_client)
        r = await api_client.get(f"/api/v1/reports/{sid}/text")
        assert r.status_code in (200, 404)

    async def test_get_report_nonexistent_session(self, api_client):
        r = await api_client.get(f"/api/v1/reports/{uuid.uuid4()}")
        assert r.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# Agents
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestAgentsRoutes:
    async def test_list_agents_200(self, api_client):
        r = await api_client.get("/api/v1/agents")
        assert r.status_code == 200

    async def test_list_agents_is_list(self, api_client):
        r = await api_client.get("/api/v1/agents")
        body = r.json()
        assert isinstance(body, list)

    async def test_list_agents_count(self, api_client):
        r = await api_client.get("/api/v1/agents")
        body = r.json()
        assert len(body) == 5

    async def test_list_agents_have_required_fields(self, api_client):
        r = await api_client.get("/api/v1/agents")
        for agent in r.json():
            assert "name" in agent
            assert "role" in agent
            assert "status" in agent

    @pytest.mark.parametrize("agent_name", [
        "research", "analyst", "writer", "fact_checker", "visualizer"
    ])
    async def test_get_agent_by_name(self, api_client, agent_name):
        r = await api_client.get(f"/api/v1/agents/{agent_name}")
        assert r.status_code == 200
        assert r.json()["role"] == agent_name

    async def test_get_unknown_agent_returns_400(self, api_client):
        r = await api_client.get("/api/v1/agents/unknown_bot")
        assert r.status_code == 400


# ─────────────────────────────────────────────────────────────────────────────
# Documents
# ─────────────────────────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestDocumentsRoutes:
    async def test_list_documents_200(self, api_client):
        r = await api_client.get("/api/v1/documents")
        assert r.status_code == 200

    async def test_list_documents_has_total(self, api_client):
        r = await api_client.get("/api/v1/documents")
        assert "total" in r.json()

    async def test_upload_document(self, api_client, tmp_path):
        f = tmp_path / "test_doc.txt"
        f.write_text("This is a test document for research.")
        with open(f, "rb") as fh:
            r = await api_client.post(
                "/api/v1/documents/upload",
                files={"files": ("test_doc.txt", fh, "text/plain")},
            )
        assert r.status_code in (201, 200)

    async def test_upload_invalid_extension_rejected(self, api_client, tmp_path):
        f = tmp_path / "malware.exe"
        f.write_bytes(b"MZ executable")
        with open(f, "rb") as fh:
            r = await api_client.post(
                "/api/v1/documents/upload",
                files={"files": ("malware.exe", fh, "application/octet-stream")},
            )
        assert r.status_code in (400, 422)

    async def test_delete_nonexistent_file_404(self, api_client):
        r = await api_client.delete("/api/v1/documents/nonexistent_file.pdf")
        assert r.status_code == 404

    async def test_path_traversal_rejected(self, api_client):
        r = await api_client.delete("/api/v1/documents/..%2F..%2Fetc%2Fpasswd")
        assert r.status_code in (400, 404)
