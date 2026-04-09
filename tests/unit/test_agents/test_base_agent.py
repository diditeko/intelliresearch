"""
Unit tests for src/agents/base_agent.py

Tests AgentState, AgentStatus, AgentMessage, and the BaseAgent execution
contract using a minimal concrete subclass.
"""

from __future__ import annotations

from typing import Dict
from unittest.mock import MagicMock

import pytest

from src.agents.base_agent import (
    AgentMessage,
    AgentRole,
    AgentState,
    AgentStatus,
    BaseAgent,
)


# ---------------------------------------------------------------------------
# Minimal concrete subclass for testing abstract methods
# ---------------------------------------------------------------------------

class EchoAgent(BaseAgent):
    """Concrete agent that echoes its task back as the result."""

    def __init__(self, llm=None, should_fail=False, **kwargs):
        super().__init__(
            name="Echo Agent",
            role=AgentRole.RESEARCH,
            llm=llm or MagicMock(),
            **kwargs,
        )
        self._should_fail = should_fail

    def _validate_input(self, task: str) -> bool:
        if not task or not task.strip():
            raise ValueError("Empty task")
        return True

    def _process_task(self, task: str, context: Dict = None) -> Dict:
        if self._should_fail:
            raise RuntimeError("Simulated failure")
        return {"echo": task, "context": context or {}}

    def get_capabilities(self):
        return ["echo"]


# ---------------------------------------------------------------------------
# AgentStatus
# ---------------------------------------------------------------------------

class TestAgentStatus:
    def test_all_statuses_exist(self):
        statuses = {s.value for s in AgentStatus}
        assert "idle" in statuses
        assert "thinking" in statuses
        assert "acting" in statuses
        assert "completed" in statuses
        assert "failed" in statuses


# ---------------------------------------------------------------------------
# AgentState
# ---------------------------------------------------------------------------

class TestAgentState:
    def test_default_state(self):
        state = AgentState()
        assert state.status == AgentStatus.IDLE
        assert state.current_task is None
        assert state.observations == []
        assert state.thoughts == []
        assert state.actions == []
        assert state.memory == {}

    def test_update_status(self):
        state = AgentState()
        state.update_status(AgentStatus.THINKING)
        assert state.status == AgentStatus.THINKING

    def test_status_transitions(self):
        state = AgentState()
        for status in [AgentStatus.THINKING, AgentStatus.ACTING, AgentStatus.COMPLETED]:
            state.update_status(status)
            assert state.status == status


# ---------------------------------------------------------------------------
# AgentMessage
# ---------------------------------------------------------------------------

class TestAgentMessage:
    def test_to_dict_keys(self):
        msg = AgentMessage(
            sender="agent_a",
            receiver="agent_b",
            content="Hello",
            message_type="task",
        )
        d = msg.to_dict()
        assert d["sender"] == "agent_a"
        assert d["receiver"] == "agent_b"
        assert d["content"] == "Hello"
        assert d["message_type"] == "task"
        assert "timestamp" in d

    def test_default_metadata(self):
        msg = AgentMessage(sender="a", receiver="b", content="x", message_type="t")
        assert msg.metadata == {}

    def test_custom_metadata(self):
        msg = AgentMessage(
            sender="a", receiver="b", content="x", message_type="t",
            metadata={"priority": "high"}
        )
        assert msg.metadata["priority"] == "high"


# ---------------------------------------------------------------------------
# BaseAgent.execute — success path
# ---------------------------------------------------------------------------

class TestBaseAgentExecuteSuccess:
    @pytest.fixture
    def agent(self):
        return EchoAgent()

    def test_returns_success_true(self, agent):
        result = agent.execute("What is 2+2?")
        assert result["success"] is True

    def test_result_contains_echo(self, agent):
        result = agent.execute("test query here")
        assert result["result"]["echo"] == "test query here"

    def test_agent_name_in_result(self, agent):
        result = agent.execute("query")
        assert result["agent"] == "Echo Agent"

    def test_role_in_result(self, agent):
        result = agent.execute("query")
        assert result["role"] == AgentRole.RESEARCH.value

    def test_task_count_increments(self, agent):
        assert agent.task_count == 0
        agent.execute("q1")
        agent.execute("q2")
        assert agent.task_count == 2

    def test_success_count_increments(self, agent):
        agent.execute("q1")
        assert agent.success_count == 1

    def test_state_is_completed_after_success(self, agent):
        agent.execute("query")
        assert agent.state.status == AgentStatus.COMPLETED

    def test_metadata_has_success_rate(self, agent):
        result = agent.execute("q")
        assert "success_rate" in result["metadata"]
        assert result["metadata"]["success_rate"] == 1.0

    def test_context_passed_through(self, agent):
        ctx = {"key": "value"}
        result = agent.execute("query", context=ctx)
        assert result["result"]["context"] == ctx

    def test_observations_in_result(self, agent):
        result = agent.execute("query")
        assert "observations" in result
        assert isinstance(result["observations"], list)

    def test_thoughts_in_result(self, agent):
        result = agent.execute("query")
        assert "thoughts" in result
        assert isinstance(result["thoughts"], list)


# ---------------------------------------------------------------------------
# BaseAgent.execute — failure path
# ---------------------------------------------------------------------------

class TestBaseAgentExecuteFailure:
    @pytest.fixture
    def failing_agent(self):
        return EchoAgent(should_fail=True)

    def test_returns_success_false(self, failing_agent):
        result = failing_agent.execute("query")
        assert result["success"] is False

    def test_error_key_present(self, failing_agent):
        result = failing_agent.execute("query")
        assert "error" in result
        assert "Simulated failure" in result["error"]

    def test_failure_count_increments(self, failing_agent):
        failing_agent.execute("q1")
        assert failing_agent.failure_count == 1

    def test_state_is_failed(self, failing_agent):
        failing_agent.execute("query")
        assert failing_agent.state.status == AgentStatus.FAILED

    def test_success_rate_zero_after_all_failures(self, failing_agent):
        failing_agent.execute("q1")
        failing_agent.execute("q2")
        result = failing_agent.execute("q3")
        assert result["metadata"]["success_rate"] == 0.0


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------

class TestBaseAgentInputValidation:
    def test_empty_task_returns_failure(self):
        agent = EchoAgent()
        result = agent.execute("")
        assert result["success"] is False

    def test_whitespace_only_task_returns_failure(self):
        agent = EchoAgent()
        result = agent.execute("   ")
        assert result["success"] is False


# ---------------------------------------------------------------------------
# Counters and success rate
# ---------------------------------------------------------------------------

class TestBaseAgentCounters:
    def test_mixed_success_rate(self):
        success = EchoAgent(should_fail=False)
        failure = EchoAgent(should_fail=True)

        # Can't swap fail/success mid-run on same instance easily,
        # so test independently
        for _ in range(3):
            success.execute("q")
        assert success.success_count == 3
        assert success.task_count == 3

        for _ in range(2):
            failure.execute("q")
        assert failure.failure_count == 2
        assert failure.task_count == 2
