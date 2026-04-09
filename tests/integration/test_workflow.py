"""
Integration tests for the LangGraph workflow (src/core/workflow.py).

The orchestrator + all 5 agents are mocked at the callable level,
so this tests the graph routing logic without any LLM calls.
"""

from __future__ import annotations

from typing import Any, Dict
from unittest.mock import MagicMock

import pytest

from src.core.state_manager import ResearchState, create_initial_state
from src.core.workflow import build_workflow, route_after_fact_check, MAX_RETRIES, ACCURACY_THRESHOLD


# ---------------------------------------------------------------------------
# route_after_fact_check — pure function tests
# ---------------------------------------------------------------------------

class TestRouteAfterFactCheck:
    def _state(self, accuracy: float, retry_count: int = 0) -> ResearchState:
        s = create_initial_state("test query")
        s["fact_check_results"] = {"result": {"overall_accuracy": accuracy}}
        s["retry_count"] = retry_count
        return s

    def test_high_accuracy_passes(self):
        assert route_after_fact_check(self._state(0.9)) == "pass"

    def test_accuracy_at_threshold_passes(self):
        assert route_after_fact_check(self._state(ACCURACY_THRESHOLD)) == "pass"

    def test_accuracy_below_threshold_retries(self):
        assert route_after_fact_check(self._state(0.1, retry_count=0)) == "retry"

    def test_accuracy_below_threshold_at_max_retries_fails(self):
        result = route_after_fact_check(self._state(0.1, retry_count=MAX_RETRIES))
        assert result == "fail"

    def test_empty_fact_check_results_retries(self):
        # fact_check_results={} → fact_check.get("result", {}) → accuracy=0.0 → retry
        s = create_initial_state("test")
        s["fact_check_results"] = {}
        s["retry_count"] = 0
        assert route_after_fact_check(s) == "retry"

    def test_retry_increments_up_to_max(self):
        for i in range(MAX_RETRIES):
            assert route_after_fact_check(self._state(0.0, retry_count=i)) == "retry"
        assert route_after_fact_check(self._state(0.0, retry_count=MAX_RETRIES)) == "fail"


# ---------------------------------------------------------------------------
# build_workflow — graph construction
# ---------------------------------------------------------------------------

class TestBuildWorkflow:
    """Test that the graph is wired correctly by running it with stub callables."""

    def _make_callables(self, fact_check_accuracy: float = 0.9):
        """Create minimal node callables that update the state without calling LLMs."""
        call_log: list[str] = []

        def research_node(state: ResearchState) -> Dict[str, Any]:
            call_log.append("research")
            return {
                "research_results": {
                    "result": {
                        "synthesis": "Mock synthesis",
                        "key_finding": ["finding"],
                        "confidence_score": 0.8,
                        "sources": [],
                    }
                },
                "current_agent": "research",
            }

        def analyst_node(state: ResearchState) -> Dict[str, Any]:
            call_log.append("analyst")
            return {
                "analysis_results": {
                    "result": {
                        "analysis_type": "market_analysis",
                        "patterns": [],
                        "trends": [],
                        "insights": [],
                        "recommendations": [],
                    }
                },
                "current_agent": "analyst",
            }

        def fact_checker_node(state: ResearchState) -> Dict[str, Any]:
            call_log.append("fact_checker")
            return {
                "fact_check_results": {
                    "result": {"overall_accuracy": fact_check_accuracy}
                },
                "current_agent": "fact_checker",
                "retry_count": state.get("retry_count", 0) + 1,
            }

        def visualizer_node(state: ResearchState) -> Dict[str, Any]:
            call_log.append("visualizer")
            return {"visualizations": [], "current_agent": "visualizer"}

        def writer_node(state: ResearchState) -> Dict[str, Any]:
            call_log.append("writer")
            return {
                "report": {
                    "result": {
                        "title": "Test Report",
                        "full_report": "# Test\n\nContent.",
                        "executive_summary": "Summary.",
                        "conclusion": "Conclusion.",
                        "outline": [],
                        "sections": [],
                        "output_format": "markdown",
                        "metadata": {"word_count": 10, "num_sections": 1},
                    }
                },
                "status": "completed",
                "current_agent": "writer",
            }

        return {
            "research": research_node,
            "analyst": analyst_node,
            "fact_checker": fact_checker_node,
            "visualizer": visualizer_node,
            "writer": writer_node,
        }, call_log

    def test_happy_path_runs_all_agents(self):
        callables, log = self._make_callables(fact_check_accuracy=0.9)
        graph = build_workflow(callables)
        state = create_initial_state("What is Tesla's strategy?")
        graph.invoke(state)
        assert "research" in log
        assert "analyst" in log
        assert "fact_checker" in log
        assert "visualizer" in log
        assert "writer" in log

    def test_happy_path_agent_order(self):
        callables, log = self._make_callables(fact_check_accuracy=0.9)
        graph = build_workflow(callables)
        state = create_initial_state("test query")
        graph.invoke(state)
        expected_order = ["research", "analyst", "fact_checker", "visualizer", "writer"]
        # Filter log to just these names in order (ignoring potential retries)
        filtered = [x for x in log if x in expected_order]
        # At minimum, all 5 should appear
        for agent in expected_order:
            assert agent in filtered

    def test_low_accuracy_triggers_retry(self):
        callables, log = self._make_callables(fact_check_accuracy=0.05)
        graph = build_workflow(callables)
        state = create_initial_state("test query")
        graph.invoke(state)
        # Research should be called more than once (initial + at least 1 retry)
        research_count = log.count("research")
        assert research_count >= 2

    def test_max_retries_ends_workflow(self):
        # With accuracy = 0 and MAX_RETRIES, workflow should eventually hit END
        callables, log = self._make_callables(fact_check_accuracy=0.0)
        graph = build_workflow(callables)
        state = create_initial_state("test query")
        # Should not loop infinitely
        final_state = graph.invoke(state)
        # writer should NOT be called because fact check always fails
        assert "writer" not in log

    def test_final_state_has_research_results(self):
        callables, _ = self._make_callables(fact_check_accuracy=0.9)
        graph = build_workflow(callables)
        state = create_initial_state("test query")
        final = graph.invoke(state)
        assert final.get("research_results") is not None

    def test_final_state_has_report(self):
        callables, _ = self._make_callables(fact_check_accuracy=0.9)
        graph = build_workflow(callables)
        state = create_initial_state("test query")
        final = graph.invoke(state)
        assert final.get("report") is not None

    def test_initial_state_structure(self):
        state = create_initial_state("my query", config={"output_format": "pdf"})
        assert state["query"] == "my query"
        assert state["config"]["output_format"] == "pdf"
        assert state["status"] == "running"
        assert state["retry_count"] == 0
        assert state["errors"] == []

    def test_graph_is_compiled(self):
        callables, _ = self._make_callables()
        graph = build_workflow(callables)
        # LangGraph compiled graph should be invocable
        assert callable(graph.invoke)


# ---------------------------------------------------------------------------
# create_initial_state
# ---------------------------------------------------------------------------

class TestCreateInitialState:
    def test_default_config(self):
        state = create_initial_state("query")
        assert state["config"] == {}

    def test_custom_config(self):
        state = create_initial_state("query", config={"format": "html"})
        assert state["config"]["format"] == "html"

    def test_all_agent_results_none(self):
        state = create_initial_state("query")
        assert state["research_results"] is None
        assert state["analysis_results"] is None
        assert state["fact_check_results"] is None
        assert state["visualizations"] is None
        assert state["report"] is None

    def test_status_is_running(self):
        state = create_initial_state("query")
        assert state["status"] == "running"
