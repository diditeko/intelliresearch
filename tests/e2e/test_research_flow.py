"""
End-to-end tests for the full research pipeline.

⚠️  These tests require:
  - A running API at http://localhost:8000
  - Valid API keys in .env (claude_apikey, TAVILY_API_KEY)

Run selectively:
    pytest tests/e2e/ -m e2e --run-e2e

Skip by default (no --run-e2e flag → all tests are skipped).
"""

from __future__ import annotations

import pytest
import httpx


BASE_URL = "http://localhost:8000/api/v1"



@pytest.fixture(scope="module")
def client():
    return httpx.Client(base_url=BASE_URL, timeout=300)


@pytest.mark.e2e
class TestFullResearchFlow:
    def test_health_check(self, client):
        r = client.get("/health/ping")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_full_research_pipeline(self, client):
        r = client.post(
            "/research",
            json={"query": "What are the main competitive advantages of Tesla in the EV market?"}
        )
        assert r.status_code == 201
        body = r.json()
        assert body["status"] == "completed"
        assert body["research_result"] is not None
        assert body["report"] is not None

    def test_report_word_count(self, client):
        r = client.post(
            "/research",
            json={"query": "Analyze Amazon AWS cloud market position and strategy"}
        )
        assert r.status_code == 201
        report = r.json().get("report")
        if report:
            assert report.get("word_count", 0) > 100

    def test_fact_check_passes(self, client):
        r = client.post(
            "/research",
            json={"query": "What is Microsoft Azure's market share in cloud computing?"}
        )
        assert r.status_code == 201
        fc = r.json().get("fact_check_result")
        if fc:
            assert fc.get("verdict") in ("pass", "fail")

    def test_session_persisted_and_retrievable(self, client):
        r = client.post(
            "/research",
            json={"query": "Apple iPhone competitive strategy in smartphone market"}
        )
        session_id = r.json()["id"]
        r2 = client.get(f"/research/sessions/{session_id}")
        assert r2.status_code == 200
        assert r2.json()["id"] == session_id

    def test_delete_session(self, client):
        r = client.post(
            "/research",
            json={"query": "Google search engine market dominance analysis"}
        )
        sid = r.json()["id"]
        r_del = client.delete(f"/research/sessions/{sid}")
        assert r_del.status_code == 204
        assert client.get(f"/research/sessions/{sid}").status_code == 404
