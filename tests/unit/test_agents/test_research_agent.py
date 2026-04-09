"""
Unit tests for src/agents/research_agent.py

LLM and external tools are mocked — no API calls, no Qdrant.
"""

from __future__ import annotations

from typing import Dict, List
from unittest.mock import MagicMock, patch

import pytest

from src.agents.research_agent import ResearchAgent, ResearchResult


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_agent(
    synthesis: str = "Tesla leads the EV market through vertical integration.",
    key_findings: List[str] = None,
    web_results: List[Dict] = None,
    kb_docs: List = None,
) -> ResearchAgent:
    """
    Build a ResearchAgent with mocked LLM chains and tools.

    The LangChain chain (prompt | llm | StrOutputParser) is bypassed by
    patching the private _synthesize_findings, _extract_key_findings, and
    _calculate_confidence methods directly — this avoids Pydantic validation
    issues when StrOutputParser receives a MagicMock instead of an AIMessage.
    """
    llm = MagicMock()

    web_tool = MagicMock()
    web_tool.invoke.return_value = web_results or [
        {
            "title": "Tesla News",
            "url": "https://example.com",
            "content": "Tesla is a leading EV company.",
            "score": 0.9,
        }
    ]

    retriever = MagicMock()
    retriever.retrieve_documents_only.return_value = kb_docs or []

    agent = ResearchAgent(
        llm=llm,
        retriever=retriever,
        web_search_tool=web_tool,
    )

    # Patch LLM-dependent methods to return deterministic values
    agent._synthesize_findings = MagicMock(return_value=synthesis)
    agent._extract_key_findings = MagicMock(
        return_value=key_findings or ["Battery tech advantage", "OTA software updates"]
    )
    agent._calculate_confidence = MagicMock(return_value=0.82)
    agent._store_in_knowledge_base = MagicMock()

    return agent


# ---------------------------------------------------------------------------
# ResearchResult dataclass
# ---------------------------------------------------------------------------

class TestResearchResult:
    def test_to_dict_has_required_keys(self):
        result = ResearchResult(
            query="test",
            sources=[],
            synthesis="Some synthesis",
            key_finding=["finding1"],
            confidence_score=0.8,
        )
        d = result.to_dict()
        assert "query" in d
        assert "synthesis" in d
        assert "key_finding" in d
        assert "confidence_score" in d
        assert "sources" in d

    def test_timestamp_auto_set(self):
        result = ResearchResult(
            query="test", sources=[], synthesis="", key_finding=[], confidence_score=0.5
        )
        assert result.timestamp is not None

    def test_custom_timestamp_preserved(self):
        from datetime import datetime
        ts = datetime(2024, 1, 1, 12, 0, 0)
        result = ResearchResult(
            query="q", sources=[], synthesis="", key_finding=[], confidence_score=0.5,
            timestamp=ts
        )
        assert result.timestamp == ts


# ---------------------------------------------------------------------------
# ResearchAgent initialization
# ---------------------------------------------------------------------------

class TestResearchAgentInit:
    def test_name_default(self):
        agent = ResearchAgent(llm=MagicMock())
        assert "research" in agent.name.lower() or agent.name == "Research Agent"

    def test_role_is_research(self):
        from src.agents.base_agent import AgentRole
        agent = ResearchAgent(llm=MagicMock())
        assert agent.role == AgentRole.RESEARCH

    def test_initial_counters(self):
        agent = ResearchAgent(llm=MagicMock())
        assert agent.task_count == 0
        assert agent.success_count == 0

    def test_research_history_empty(self):
        agent = ResearchAgent(llm=MagicMock())
        assert agent.research_history == []


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------

class TestResearchAgentValidation:
    def test_empty_query_fails(self):
        agent = _make_agent()
        result = agent.execute("")
        assert result["success"] is False

    def test_whitespace_query_fails(self):
        agent = _make_agent()
        result = agent.execute("   ")
        assert result["success"] is False

    def test_valid_query_passes(self):
        agent = _make_agent()
        result = agent.execute("What is Tesla's market strategy?")
        assert result["success"] is True


# ---------------------------------------------------------------------------
# execute() — success path
# ---------------------------------------------------------------------------

class TestResearchAgentExecute:
    def test_returns_success_true(self):
        agent = _make_agent()
        result = agent.execute("What is Tesla's competitive moat?")
        assert result["success"] is True

    def test_result_has_research_fields(self):
        agent = _make_agent()
        result = agent.execute("Tesla battery technology")
        r = result["result"]
        assert "synthesis" in r
        assert "key_finding" in r
        assert "confidence_score" in r
        assert "sources" in r

    def test_confidence_score_in_range(self):
        agent = _make_agent()
        result = agent.execute("Tesla market analysis")
        score = result["result"]["confidence_score"]
        assert 0.0 <= score <= 1.0

    def test_key_findings_is_list(self):
        agent = _make_agent(key_findings=["Finding one", "Finding two", "Finding three"])
        result = agent.execute("query")
        assert isinstance(result["result"]["key_finding"], list)

    def test_sources_is_list(self):
        agent = _make_agent()
        result = agent.execute("query")
        assert isinstance(result["result"]["sources"], list)

    def test_history_updated_after_execute(self):
        agent = _make_agent()
        agent.execute("query")
        assert len(agent.research_history) == 1

    def test_web_tool_called(self):
        agent = _make_agent()
        agent.execute("Tesla EV market")
        assert agent.web_search_tool.invoke.called

    def test_retriever_called_if_present(self):
        agent = _make_agent()
        agent.execute("Tesla EV market")
        assert agent.retriever.retrieve_documents_only.called

    def test_no_retriever_still_works(self):
        web = MagicMock()
        web.invoke.return_value = [{"title": "t", "url": "u", "content": "c", "score": 0.8}]

        agent = ResearchAgent(llm=MagicMock(), retriever=None, web_search_tool=web)
        agent._synthesize_findings = MagicMock(return_value="Synthesis without retriever")
        agent._extract_key_findings = MagicMock(return_value=["finding one"])
        agent._calculate_confidence = MagicMock(return_value=0.7)
        agent._store_in_knowledge_base = MagicMock()

        result = agent.execute("query without retriever")
        assert result["success"] is True

    def test_web_search_failure_handled_gracefully(self):
        """If web search throws, agent should still complete (or fail cleanly)."""
        llm = MagicMock()
        msg = MagicMock()
        msg.content = "Synthesis from KB only"
        llm.invoke.return_value = msg
        chain = MagicMock()
        chain.invoke.return_value = "KB synthesis"
        llm.__or__ = MagicMock(return_value=chain)

        web = MagicMock()
        web.invoke.side_effect = Exception("Network error")

        retriever = MagicMock()
        retriever.retrieve_documents_only.return_value = []

        agent = ResearchAgent(llm=llm, retriever=retriever, web_search_tool=web)
        result = agent.execute("query with failing web search")
        # Should either succeed (graceful fallback) or fail cleanly — not raise
        assert "success" in result


# ---------------------------------------------------------------------------
# Store in RAG (context flag)
# ---------------------------------------------------------------------------

class TestStoreInRAG:
    def test_store_in_rag_not_called_when_disabled(self):
        agent = _make_agent()
        # _store_in_knowledge_base is already a MagicMock from _make_agent
        agent.execute("query", context={"store_in_rag": False})
        agent._store_in_knowledge_base.assert_not_called()
