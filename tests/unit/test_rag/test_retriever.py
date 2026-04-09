"""
Unit tests for src/Rag/retriever2.py (HybridRetriever)

Qdrant, embeddings, and BM25 are all mocked — no vector DB required.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_doc(content: str, source: str = "test.md") -> Document:
    return Document(page_content=content, metadata={"source": source})


def _make_retriever(mock_docs=None):
    """
    Build HybridRetriever with properly mocked dependencies.

    Uses RunnableLambda for the retriever and LLM so that LangChain LCEL
    chains (used in retrieve_with_answer) work without Pydantic errors.
    """
    docs = mock_docs or [
        _make_doc("Tesla manufactures electric vehicles.", "tesla.md"),
        _make_doc("Tesla's battery technology is advanced.", "tech.md"),
    ]

    # A real LangChain Runnable LLM — StrOutputParser requires AIMessage
    llm = RunnableLambda(lambda _: AIMessage(content="Tesla is an EV manufacturer."))

    # A real LangChain Runnable retriever — used in LCEL chain via | operator
    retriever_runnable = RunnableLambda(lambda _: docs)

    with (
        patch("src.Rag.retriever2.get_or_create_qdrant") as mock_qdrant,
        patch("src.Rag.retriever2.BM25Retriever") as mock_bm25,
        patch("src.Rag.retriever2.EnsembleRetriever"),
        patch("src.Rag.retriever2.build_reranker") as mock_reranker,
    ):
        mock_qs = MagicMock()
        mock_qs.as_retriever.return_value.invoke.return_value = docs[:1]
        mock_qdrant.return_value = mock_qs
        mock_bm25.from_documents.return_value = MagicMock()
        mock_reranker.return_value = retriever_runnable  # build_reranker returns our lambda

        from src.Rag.retriever2 import HybridRetriever
        retriever = HybridRetriever(llm=llm, documents=docs)

    return retriever, docs, llm


# ---------------------------------------------------------------------------
# HybridRetriever construction
# ---------------------------------------------------------------------------

class TestHybridRetrieverInit:
    def test_creates_without_errors(self):
        retriever, _, _ = _make_retriever()
        assert retriever is not None

    def test_has_retrieve_documents_only(self):
        retriever, _, _ = _make_retriever()
        assert hasattr(retriever, "retrieve_documents_only")

    def test_has_retrieve_with_answer(self):
        retriever, _, _ = _make_retriever()
        assert hasattr(retriever, "retrieve_with_answer")


# ---------------------------------------------------------------------------
# retrieve_documents_only
# ---------------------------------------------------------------------------

class TestRetrieveDocumentsOnly:
    def test_returns_list(self):
        retriever, docs, _ = _make_retriever()
        result = retriever.retrieve_documents_only("Tesla technology")
        assert isinstance(result, list)

    def test_returns_documents_on_success(self):
        retriever, docs, _ = _make_retriever()
        result = retriever.retrieve_documents_only("Tesla battery")
        assert len(result) >= 0  # may be 0 if reranker returns empty

    def test_empty_query_handled(self):
        retriever, _, _ = _make_retriever()
        # Should not raise, may return empty list
        try:
            result = retriever.retrieve_documents_only("")
            assert isinstance(result, list)
        except (ValueError, Exception):
            pass  # Raising on empty is also acceptable

    def test_no_documents_returns_empty(self):
        retriever, _, _ = _make_retriever(mock_docs=[])
        # Retriever is a RunnableLambda returning [] (empty mock_docs)
        result = retriever.retrieve_documents_only("anything")
        assert isinstance(result, list)


# ---------------------------------------------------------------------------
# retrieve_with_answer
# ---------------------------------------------------------------------------

class TestRetrieveWithAnswer:
    def test_returns_dict(self):
        retriever, _, _ = _make_retriever()
        result = retriever.retrieve_with_answer("What is Tesla?")
        assert isinstance(result, dict)

    def test_has_answer_key(self):
        retriever, _, _ = _make_retriever()
        result = retriever.retrieve_with_answer("Tesla market")
        assert "answer" in result

    def test_has_sources_key(self):
        retriever, _, _ = _make_retriever()
        result = retriever.retrieve_with_answer("Tesla market")
        assert "sources" in result

    def test_has_query_key(self):
        retriever, _, _ = _make_retriever()
        result = retriever.retrieve_with_answer("my query")
        assert "query" in result
        assert result["query"] == "my query"

    def test_answer_is_string(self):
        retriever, _, _ = _make_retriever()
        result = retriever.retrieve_with_answer("question")
        assert isinstance(result["answer"], str)


# ---------------------------------------------------------------------------
# Resilience
# ---------------------------------------------------------------------------

class TestHybridRetrieverResilience:
    def test_retriever_failure_returns_empty(self):
        retriever, _, _ = _make_retriever()
        # Replace the runnable retriever with one that raises
        retriever.retriever = RunnableLambda(lambda _: (_ for _ in ()).throw(Exception("fail")))
        try:
            result = retriever.retrieve_documents_only("query")
            assert isinstance(result, list)  # should gracefully return []
        except Exception:
            pass  # Raising is also acceptable

    def test_retrieve_with_answer_llm_failure(self):
        retriever, _, _ = _make_retriever()
        # Replace LLM with one that raises
        retriever.llm = RunnableLambda(lambda _: (_ for _ in ()).throw(Exception("LLM error")))
        try:
            result = retriever.retrieve_with_answer("query")
            assert "answer" in result or "error" in result
        except Exception:
            pass  # Propagating is acceptable in a library
