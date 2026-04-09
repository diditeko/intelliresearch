"""
Unit tests for src/core/cost_tracker.py

No LLM calls — all token counts are injected directly.
"""

from __future__ import annotations

import pytest

from src.core.cost_tracker import (
    CostTracker,
    CostCallbackHandler,
    estimate_cost,
    get_tracker,
)


# ---------------------------------------------------------------------------
# estimate_cost
# ---------------------------------------------------------------------------

class TestEstimateCost:
    def test_sonnet_input_pricing(self):
        # claude-sonnet-4-6: $3 / 1M input tokens
        cost = estimate_cost("claude-sonnet-4-6", input_tokens=1_000_000, output_tokens=0)
        assert abs(cost - 3.0) < 1e-6

    def test_sonnet_output_pricing(self):
        # claude-sonnet-4-6: $15 / 1M output tokens
        cost = estimate_cost("claude-sonnet-4-6", input_tokens=0, output_tokens=1_000_000)
        assert abs(cost - 15.0) < 1e-6

    def test_opus_more_expensive_than_sonnet(self):
        cost_opus = estimate_cost("claude-opus-4-6", 1000, 1000)
        cost_sonnet = estimate_cost("claude-sonnet-4-6", 1000, 1000)
        assert cost_opus > cost_sonnet

    def test_haiku_cheapest(self):
        cost_haiku = estimate_cost("claude-haiku-4-5", 1000, 1000)
        cost_sonnet = estimate_cost("claude-sonnet-4-6", 1000, 1000)
        assert cost_haiku < cost_sonnet

    def test_unknown_model_uses_default(self):
        cost_unknown = estimate_cost("some-future-model-xyz", 1000, 1000)
        cost_default = estimate_cost("claude-sonnet-4-6", 1000, 1000)
        assert cost_unknown == cost_default

    def test_zero_tokens_zero_cost(self):
        assert estimate_cost("claude-sonnet-4-6", 0, 0) == 0.0

    def test_partial_million_tokens(self):
        # 500 input tokens at $3/M = 500 * 3 / 1_000_000 = $0.0015
        cost = estimate_cost("claude-sonnet-4-6", 500, 0)
        assert abs(cost - 0.0015) < 1e-9


# ---------------------------------------------------------------------------
# CostTracker — session lifecycle
# ---------------------------------------------------------------------------

class TestCostTrackerSessions:
    def setup_method(self):
        self.tracker = CostTracker()

    def test_start_session_creates_entry(self):
        sid = "session-001"
        session = self.tracker.start_session(sid)
        assert session.session_id == sid

    def test_session_summary_returns_dict(self):
        sid = "session-002"
        self.tracker.start_session(sid)
        summary = self.tracker.session_summary(sid)
        assert isinstance(summary, dict)
        assert summary["session_id"] == sid

    def test_unknown_session_returns_none(self):
        assert self.tracker.session_summary("nonexistent") is None

    def test_end_session_sets_ended_at(self):
        sid = "session-003"
        self.tracker.start_session(sid)
        self.tracker.end_session(sid)
        summary = self.tracker.session_summary(sid)
        assert summary["ended_at"] is not None

    def test_clear_session_removes_data(self):
        sid = "session-004"
        self.tracker.start_session(sid)
        removed = self.tracker.clear_session(sid)
        assert removed is True
        assert self.tracker.session_summary(sid) is None

    def test_clear_nonexistent_returns_false(self):
        assert self.tracker.clear_session("ghost") is False


# ---------------------------------------------------------------------------
# CostTracker — record
# ---------------------------------------------------------------------------

class TestCostTrackerRecord:
    def setup_method(self):
        self.tracker = CostTracker()

    def test_record_creates_call_record(self):
        sid = "rec-001"
        self.tracker.start_session(sid)
        self.tracker.record(sid, "claude-sonnet-4-6", 1000, 500, agent="research")
        summary = self.tracker.session_summary(sid)
        assert summary["num_calls"] == 1

    def test_record_accumulates_tokens(self):
        sid = "rec-002"
        self.tracker.start_session(sid)
        self.tracker.record(sid, "claude-sonnet-4-6", 1000, 500, agent="research")
        self.tracker.record(sid, "claude-sonnet-4-6", 2000, 800, agent="analyst")
        summary = self.tracker.session_summary(sid)
        assert summary["total_input_tokens"] == 3000
        assert summary["total_output_tokens"] == 1300

    def test_record_accumulates_cost(self):
        sid = "rec-003"
        self.tracker.start_session(sid)
        self.tracker.record(sid, "claude-sonnet-4-6", 1_000_000, 0, agent="research")
        summary = self.tracker.session_summary(sid)
        assert abs(summary["total_cost_usd"] - 3.0) < 1e-4

    def test_record_auto_creates_session(self):
        # record() without start_session should still work
        sid = "auto-session"
        self.tracker.record(sid, "claude-sonnet-4-6", 100, 50, agent="research")
        summary = self.tracker.session_summary(sid)
        assert summary is not None
        assert summary["num_calls"] == 1

    def test_by_agent_groups_correctly(self):
        sid = "agent-group"
        self.tracker.start_session(sid)
        self.tracker.record(sid, "claude-sonnet-4-6", 500, 200, agent="research")
        self.tracker.record(sid, "claude-sonnet-4-6", 300, 100, agent="research")
        self.tracker.record(sid, "claude-sonnet-4-6", 400, 150, agent="analyst")
        summary = self.tracker.session_summary(sid)
        by_agent = summary["by_agent"]
        assert by_agent["research"]["calls"] == 2
        assert by_agent["analyst"]["calls"] == 1
        assert by_agent["research"]["input_tokens"] == 800


# ---------------------------------------------------------------------------
# CostTracker — global summary
# ---------------------------------------------------------------------------

class TestCostTrackerGlobal:
    def setup_method(self):
        self.tracker = CostTracker()

    def test_global_summary_has_keys(self):
        summary = self.tracker.global_summary()
        assert "total_sessions" in summary
        assert "total_calls" in summary
        assert "total_cost_usd" in summary

    def test_global_accumulates_across_sessions(self):
        self.tracker.start_session("g1")
        self.tracker.record("g1", "claude-sonnet-4-6", 100, 50, "research")
        self.tracker.start_session("g2")
        self.tracker.record("g2", "claude-sonnet-4-6", 200, 80, "analyst")
        summary = self.tracker.global_summary()
        assert summary["total_calls"] == 2
        assert summary["total_input_tokens"] == 300

    def test_all_sessions_list(self):
        self.tracker.start_session("ls1")
        self.tracker.start_session("ls2")
        sessions = self.tracker.all_sessions()
        assert len(sessions) == 2


# ---------------------------------------------------------------------------
# CostCallbackHandler
# ---------------------------------------------------------------------------

class TestCostCallbackHandler:
    def test_callback_instantiates(self):
        tracker = CostTracker()
        cb = CostCallbackHandler("cb-session", agent="research", tracker=tracker)
        assert cb.session_id == "cb-session"
        assert cb.agent == "research"

    def test_on_llm_end_records_usage(self):
        from unittest.mock import MagicMock

        tracker = CostTracker()
        tracker.start_session("cb-001")
        cb = CostCallbackHandler("cb-001", agent="research", tracker=tracker)

        # Simulate LLMResult with usage in llm_output
        response = MagicMock()
        response.llm_output = {
            "usage": {"input_tokens": 500, "output_tokens": 200},
            "model": "claude-sonnet-4-6",
        }
        response.generations = []
        cb.on_llm_end(response)

        summary = tracker.session_summary("cb-001")
        assert summary["num_calls"] == 1
        assert summary["total_input_tokens"] == 500

    def test_on_llm_end_no_usage_skips(self):
        from unittest.mock import MagicMock

        tracker = CostTracker()
        tracker.start_session("cb-002")
        cb = CostCallbackHandler("cb-002", agent="writer", tracker=tracker)

        response = MagicMock()
        response.llm_output = {}
        response.generations = []
        cb.on_llm_end(response)

        summary = tracker.session_summary("cb-002")
        assert summary["num_calls"] == 0  # nothing recorded


# ---------------------------------------------------------------------------
# get_tracker singleton
# ---------------------------------------------------------------------------

class TestGetTrackerSingleton:
    def test_returns_same_instance(self):
        t1 = get_tracker()
        t2 = get_tracker()
        assert t1 is t2

    def test_is_cost_tracker(self):
        assert isinstance(get_tracker(), CostTracker)
