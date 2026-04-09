from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser
from langchain_community.retrievers import BM25Retriever
from langchain_classic.retrievers import EnsembleRetriever
from langchain_anthropic import ChatAnthropic

from langchain_core.documents import Document
from src.Rag.rerangker import build_reranker
from src.Rag.embedding import get_or_create_qdrant

import pickle
from pathlib import Path
from typing import List, Dict, Any, Optional
import os
from dotenv import load_dotenv
import logging

logger = logging.getLogger(__name__)

load_dotenv()

BM25_CACHE = Path(__file__).parent / "bm25_docs.pkl"

DEFAULT_PROMPT = """You are a helpful AI assistant.
Use the following pieces of information to answer the user's question.
If you don't know the answer, just say that you don't know.

Context:
{context}

Question:
{question}

Answer the question clearly and concisely.
"""


class HybridRetriever:
    """
    Hybrid Retriever combining:
    1. Vector Search (semantic similarity via Qdrant)
    2. BM25 (keyword matching)
    3. EnsembleRetriever (weighted merge)
    4. FlashRank (reranking)

    Provides two main methods:
    - retrieve_documents_only(query) -> List[Document]
    - retrieve_with_answer(query) -> Dict with answer + sources
    """

    def __init__(
        self,
        llm=None,
        vector_k: int = 10,
        bm25_k: int = 10,
        documents: List[Document] = None,
        final_k: int = 5,
        vector_weight: float = 0.4,
        bm25_weight: float = 0.6,
        enable_logging: bool = True,
    ):
        """
        Initialize Hybrid Retriever

        Args:
            llm: Language model instance (for retrieve_with_answer)
            vector_k: Number of results from vector search
            bm25_k: Number of results from BM25 search
            documents: Pre-chunked documents for BM25 index
            final_k: Final number of results after reranking
            vector_weight: Weight for vector retriever in ensemble
            bm25_weight: Weight for BM25 retriever in ensemble
            enable_logging: Enable detailed logging
        """
        self.llm = llm
        self.vector_k = vector_k
        self.bm25_k = bm25_k
        self.final_k = final_k
        self.enable_logging = enable_logging

        logger.info("Initializing HybridRetriever...")

        # 1. Vector retriever via Qdrant
        self.qdrant_store = get_or_create_qdrant()
        self.vector_retriever = self.qdrant_store.as_retriever(
            search_kwargs={"k": vector_k}
        )
        logger.info(f"  Vector retriever ready (k={vector_k})")

        # 2. BM25 retriever
        docs = documents if documents is not None else self._load_bm25_documents()
        self._bm25_docs: List[Document] = list(docs)
        self._bm25_weight = bm25_weight
        self._vector_weight = vector_weight
        self.bm25_retriever = BM25Retriever.from_documents(self._bm25_docs)
        self.bm25_retriever.k = bm25_k
        logger.info(f"  BM25 retriever ready (k={bm25_k}, docs={len(self._bm25_docs)})")

        # 3. Ensemble (hybrid) retriever
        self.ensemble_retriever = EnsembleRetriever(
            retrievers=[self.vector_retriever, self.bm25_retriever],
            weights=[vector_weight, bm25_weight],
        )
        logger.info(f"  Ensemble retriever ready (weights: vector={vector_weight}, bm25={bm25_weight})")

        # 4. Reranker on top of ensemble
        self.retriever = build_reranker(self.ensemble_retriever)
        logger.info(f"  Reranker ready (final_k={final_k})")

        logger.info("HybridRetriever initialized successfully")

    def _load_bm25_documents(self) -> List[Document]:
        """Load BM25 documents from cache or rebuild from chunks"""
        if BM25_CACHE.exists():
            logger.info(f"Loading BM25 docs from cache: {BM25_CACHE}")
            with open(BM25_CACHE, "rb") as f:
                return pickle.load(f)
        else:
            logger.info("No BM25 cache found, building from chunks...")
            from src.Rag.chunking import chunking_document
            docs = chunking_document()
            with open(BM25_CACHE, "wb") as f:
                pickle.dump(docs, f)
            return docs

    def retrieve_documents_only(self, query: str) -> List[Document]:
        """
        Retrieve relevant documents without generating an answer.
        This is the method called by agents in their _observe() step.

        Args:
            query: Search query

        Returns:
            List of relevant Document objects (reranked)
        """
        if self.enable_logging:
            logger.info(f"Retrieving documents for: '{query[:80]}...'")

        try:
            docs = self.retriever.invoke(query)

            if self.enable_logging:
                logger.info(f"  Retrieved {len(docs)} documents")

            return docs

        except Exception as e:
            logger.error(f"Document retrieval failed: {str(e)}")
            return []

    def retrieve_with_answer(self, query: str, prompt_template: str = None) -> Dict[str, Any]:
        """
        Full RAG pipeline: retrieve documents + generate answer with LLM.

        Args:
            query: User question
            prompt_template: Optional custom prompt template

        Returns:
            Dict with 'answer', 'sources', 'query' keys
        """
        if not self.llm:
            raise ValueError("LLM is required for retrieve_with_answer. Pass llm to constructor.")

        if self.enable_logging:
            logger.info(f"RAG query: '{query[:80]}...'")

        template = prompt_template or DEFAULT_PROMPT
        prompt = PromptTemplate(
            template=template,
            input_variables=["context", "question"],
        )

        def format_docs(docs: List[Document]) -> str:
            return "\n\n".join(doc.page_content for doc in docs)

        # Build LCEL chain
        rag_chain = (
            {
                "context": self.retriever | format_docs,
                "question": RunnablePassthrough(),
            }
            | prompt
            | self.llm
            | StrOutputParser()
        )

        answer = rag_chain.invoke(query)

        # Also retrieve the raw docs for source attribution
        sources = self.retrieve_documents_only(query)

        return {
            "answer": answer,
            "sources": [
                {
                    "content": doc.page_content[:500],
                    "metadata": doc.metadata,
                }
                for doc in sources
            ],
            "query": query,
        }

    def add_documents(self, docs: List[Document]) -> None:
        """
        Add new document chunks to both Qdrant and BM25 indices
        so they are immediately searchable without a restart.
        """
        if not docs:
            return

        # 1. Qdrant (vector index)
        self.qdrant_store.add_documents(docs)
        logger.info(f"  Added {len(docs)} chunks to Qdrant")

        # 2. BM25 — rebuild with combined corpus
        self._bm25_docs.extend(docs)
        self.bm25_retriever = BM25Retriever.from_documents(self._bm25_docs)
        self.bm25_retriever.k = self.bm25_k
        logger.info(f"  BM25 rebuilt ({len(self._bm25_docs)} total docs)")

        # 3. Rebuild ensemble + reranker
        self.ensemble_retriever = EnsembleRetriever(
            retrievers=[self.vector_retriever, self.bm25_retriever],
            weights=[self._vector_weight, self._bm25_weight],
        )
        self.retriever = build_reranker(self.ensemble_retriever)
        logger.info("  Ensemble retriever and reranker rebuilt")

        # 4. Update BM25 cache on disk
        try:
            with open(BM25_CACHE, "wb") as f:
                pickle.dump(self._bm25_docs, f)
        except Exception as e:
            logger.warning(f"  BM25 cache update failed: {e}")

    def similarity_search(self, query: str, k: int = 5) -> List[Document]:
        """
        Direct vector similarity search (bypasses BM25 and reranking).

        Args:
            query: Search query
            k: Number of results

        Returns:
            List of Document objects
        """
        return self.vector_retriever.invoke(query)[:k]
