"""
SmartOrchestrator
=================

Three-path query router for the IntelliResearch multi-agent platform.

Classification order (strict priority):
  1. Complex keywords     → multi-agent pipeline
  2. Document keywords    → RAG retrieval + LLM synthesis
  3. Domain entities      → RAG retrieval + LLM synthesis
  4. Default              → LLM only

Paths:
  simple   → LLM-only          1-2 s   ~$0.001
  document → RAG + LLM          3-5 s   ~$0.003
  complex  → 5-agent pipeline  2-3 min  ~$0.50
"""

from __future__ import annotations

import asyncio
import glob
import logging
import re
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Literal, Optional

PROCESSED_DIR = Path("data/processed")
DOCUMENTS_DIR = Path("data/documents")

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────
# Classification dictionaries
# ──────────────────────────────────────────────────────────────────────────────

QueryType = Literal["simple", "meta", "document", "complex"]

# Priority 1 — triggers full multi-agent pipeline
_COMPLEX_PATTERNS = re.compile(
    r"\b("
    # Analysis / deep-dive
    r"analys[ie]s|analyze|analyse|deep.?dive|comprehensive|in.?depth|"
    # Comparison
    r"compar(e|ison|ative|ing)|vs\.?|versus|contrast|benchmark|"
    # Trends / forecasting
    r"trends?|forecast|projection|outlook|trajectory|growth\s+driver|"
    # Strategic
    r"strateg(y|ic)|competitive\s+(advantage|landscape|position)|SWOT|"
    r"strengths?\s+and\s+weaknesses?|pros?\s+and\s+cons?|"
    # Market research (exclude "market share" — that's a document lookup)
    r"market\s+(size|analysis|structure|dynamics|opportunity)|"
    r"industry\s+(report|overview|analysis|landscape)|"
    r"macroeconomic|ecosystem|value\s+chain|"
    # Report generation
    r"write\s+(a\s+)?(report|analysis|summary|overview)|"
    r"give\s+me\s+(a\s+)?(full|complete|detailed|comprehensive)|"
    r"investigate|research\s+(the|into)|"
    # Multi-step reasoning
    r"impact\s+of|implication|assessment|evaluation|due\s+diligence|"
    r"what\s+factors|key\s+drivers?|root\s+cause"
    r")\b",
    re.IGNORECASE,
)

# Priority 2 — document keywords: specific data points in uploaded docs
_DOC_KEYWORDS = re.compile(
    r"\b("
    # Financial metrics
    r"revenue|pendapatan|profit|laba|income|earnings|sales|penjualan|"
    r"margin|EBITDA|net\s+income|gross\s+(profit|margin)|operating\s+(profit|income)|"
    r"EPS|dividend|valuation|IPO|fund(ing|ed)|raise[sd]|investment|"
    # Performance
    r"market\s+share|pangsa\s+pasar|growth|pertumbuhan|"
    r"quarterly|triwulan|annual|tahunan|year.over.year|YoY|QoQ|"
    r"performance|kinerja|result|hasil|target|guidance|"
    # Company data
    r"employee|karyawan|headcount|CEO|CTO|CFO|founder|pendiri|"
    r"headquarter|kantor\s+pusat|address|office|branch|cabang|"
    r"customer|nasabah|user|pengguna|transaction|transaksi|"
    # Scale / size
    r"how\s+much|how\s+many|berapa|total|number\s+of|jumlah|"
    r"rank(ing)?|peringkat|position|posisi|largest|terbesar|"
    # Documents / reports
    r"annual\s+report|laporan\s+tahunan|financial\s+statement|laporan\s+keuangan|"
    r"according\s+to|based\s+on|in\s+the\s+(document|report|file|data)"
    r")\b",
    re.IGNORECASE,
)

# Priority 3 — known domain entities from uploaded documents
_DOMAIN_ENTITIES = re.compile(
    r"\b("
    # Indonesian banks
    r"BCA|Bank\s+Central\s+Asia|Mandiri|Bank\s+Mandiri|"
    r"BNI|Bank\s+Negara\s+Indonesia|BRI|Bank\s+Rakyat\s+Indonesia|"
    r"CIMB|Danamon|Permata|BTN|BSI|Bank\s+Syariah|"
    # E-commerce / marketplace
    r"Tokopedia|Shopee|Bukalapak|Lazada|Blibli|JD\.?ID|Zalora|"
    r"Traveloka|Tiket\.?com|Pegipegi|"
    # Fintech / super-apps
    r"Gojek|GoTo|Grab|OVO|Dana|GoPay|ShopeePay|LinkAja|Jenius|"
    r"Kredivo|Akulaku|Amartha|Modalku|UangTeman|"
    # Telcos / tech
    r"Telkom|Telkomsel|XL\s+Axiata|Indosat|BUMN|"
    # Indices / regulators
    r"OJK|BI|Bank\s+Indonesia|IDX|IHSG|LPS"
    r")\b",
    re.IGNORECASE,
)

# Greeting / pure chitchat — always simple regardless of other signals
_GREETING_RE = re.compile(
    r"^\s*(hi+|hello+|hey+|howdy|greetings|good\s+(morning|afternoon|evening|day)|"
    r"what'?s\s+up|sup|yo|hiya|thanks?(\s+you)?|bye|goodbye|see\s+ya|ciao|"
    r"how\s+are\s+you|how'?s\s+it\s+going|nice\s+to\s+meet|pleased\s+to)\b",
    re.IGNORECASE,
)

# Meta-query: user asks ABOUT the knowledge base itself (not its contents).
# Must be answered from the document inventory, NOT from retrieved chunks,
# because chunk counts never equal document counts.
_META_QUERY_RE = re.compile(
    r"\b("
    # Counting
    r"how\s+many\s+(documents?|files?|pdfs?|docs?|reports?|papers?)|"
    r"number\s+of\s+(documents?|files?|pdfs?|docs?)|"
    r"total\s+(documents?|files?|pdfs?|docs?)|"
    # Listing / enumerating
    r"list\s+(all\s+)?(documents?|files?|pdfs?|docs?|uploads?)|"
    r"what\s+(documents?|files?|pdfs?|docs?)\s+(do\s+you\s+have|are\s+(there|uploaded|available|indexed)|exist)|"
    r"which\s+(documents?|files?|pdfs?|docs?)|"
    r"show\s+(me\s+)?(all\s+)?(documents?|files?|pdfs?|docs?|uploads?)|"
    # Inventory / catalog
    r"(document|file)\s+(list|inventory|catalog|index)|"
    r"knowledge\s+base\s+(size|contents?|inventory)|"
    # Indonesian
    r"berapa\s+(banyak\s+)?(dokumen|file|laporan)|"
    r"daftar\s+(dokumen|file)|"
    r"(dokumen|file)\s+apa\s+saja"
    r")\b",
    re.IGNORECASE,
)

# Meta-query prompt — answered purely from inventory, never from excerpts.
_META_PROMPT = """\
You are IntelliResearch. The user is asking ABOUT the document inventory itself
(how many docs exist, what's uploaded, etc.) — NOT about their contents.

━━━ AUTHORITATIVE DOCUMENT INVENTORY ━━━
Total documents in knowledge base: {doc_count}

{doc_inventory}
━━━ END INVENTORY ━━━

Rules (strict):
1. The count of DOCUMENTS is exactly {doc_count}. Never count chunks, sources, or excerpts.
2. When listing, use the exact filenames from the inventory above.
3. Do NOT invent documents that aren't in the list.
4. Be concise and direct.

Question: {question}

Answer:"""

# Document answer prompt — for content questions, retrieval-grounded.
_DOC_PROMPT = """\
You are IntelliResearch, an AI assistant with access to a knowledge base of uploaded documents.

━━━ KNOWLEDGE BASE INVENTORY ━━━
Total documents available: {doc_count}
{doc_inventory}
━━━ END INVENTORY ━━━

━━━ RETRIEVED EXCERPTS (chunks relevant to the query, may come from fewer files than listed) ━━━
{context}
━━━ END EXCERPTS ━━━

Critical rules:
1. The authoritative document COUNT is {doc_count} — from the inventory above.
   The excerpts section contains CHUNKS, not documents. Never count chunks as documents.
2. For content questions, use the excerpts and cite inline as [Source N].
3. If the answer is not in the excerpts but the document exists in inventory, say so and
   suggest a more specific query.
4. Do not hallucinate numbers, dates, or filenames.

Question: {question}

Answer:"""

# Simple LLM prompt
_SIMPLE_PROMPT = """\
You are IntelliResearch, a helpful AI research assistant.
Answer the user's message clearly and concisely.
- For greetings: reply warmly and mention you can answer research questions or search documents.
- For general knowledge: answer directly without fabricating specific data.

User: {question}"""


# ──────────────────────────────────────────────────────────────────────────────
# SmartOrchestrator
# ──────────────────────────────────────────────────────────────────────────────

def _get_doc_inventory() -> List[str]:
    """
    Return a sorted list of document names from the processed directory.
    Falls back to the raw uploads directory if processed is empty.
    """
    names: List[str] = []

    if PROCESSED_DIR.exists():
        names = sorted(
            p.name for p in PROCESSED_DIR.iterdir()
            if p.is_file() and p.suffix.lower() == ".md"
        )

    if not names and DOCUMENTS_DIR.exists():
        names = sorted(
            p.name for p in DOCUMENTS_DIR.iterdir()
            if p.is_file()
        )

    return names


class SmartOrchestrator:
    """
    Routes queries to the correct processing path based on content analysis.

    Args:
        llm:                  LangChain LLM instance (Claude, etc.)
        retriever:            HybridRetriever (vector + BM25 + reranker)
        agent_orchestrator:   Existing Orchestrator for the multi-agent pipeline
        min_doc_score:        Minimum retrieval confidence to trust RAG results (0-1)
    """

    def __init__(
        self,
        llm,
        retriever=None,
        agent_orchestrator=None,
        min_doc_score: float = 0.0,
    ):
        self.llm = llm
        self.retriever = retriever
        self.agent_orchestrator = agent_orchestrator
        self.min_doc_score = min_doc_score
        logger.info(
            f"SmartOrchestrator ready — "
            f"retriever={'yes' if retriever else 'no'}, "
            f"multi-agent={'yes' if agent_orchestrator else 'no'}"
        )

    # ── Classification ────────────────────────────────────────────────────────

    def classify(self, query: str) -> QueryType:
        """
        Classify *query* into simple | document | complex.

        Priority:
          1. Greeting / chitchat          → simple  (override everything)
          2. Complex analysis keywords    → complex
          3. Document / financial terms   → document
          4. Known domain entities        → document
          5. Default                      → simple
        """
        text = query.strip()
        if not text:
            return "simple"

        words = text.split()
        wc = len(words)

        logger.debug(f"Classifying ({wc}w): {text[:80]!r}")

        # Step 1 — pure greeting: never hit RAG
        if _GREETING_RE.match(text) and wc <= 6:
            logger.debug("  → simple (greeting)")
            return "simple"

        # Step 1.5 — meta-query about the knowledge base itself
        # (must be checked before complex, otherwise "list documents about X" mis-routes)
        if _META_QUERY_RE.search(text):
            logger.debug("  → meta (inventory query)")
            return "meta"

        # Step 2 — complex/analysis keywords (highest priority after greeting)
        if _COMPLEX_PATTERNS.search(text):
            logger.debug(f"  → complex (keyword: {_COMPLEX_PATTERNS.search(text).group()!r})")
            return "complex"

        # Step 3 — document/financial keywords
        m = _DOC_KEYWORDS.search(text)
        if m:
            logger.debug(f"  → document (keyword: {m.group()!r})")
            return "document"

        # Step 4 — domain entity match
        m = _DOMAIN_ENTITIES.search(text)
        if m:
            logger.debug(f"  → document (entity: {m.group()!r})")
            return "document"

        # Step 5 — very long query → likely complex
        if wc >= 20:
            logger.debug("  → complex (long query)")
            return "complex"

        # Step 6 — default
        logger.debug("  → simple (default)")
        return "simple"

    # ── Main entry point ──────────────────────────────────────────────────────

    async def run(
        self,
        query: str,
        session_id: str,
        on_event: Optional[Callable[[Dict], Awaitable[None]]] = None,
    ) -> Dict[str, Any]:
        """
        Classify and route the query, streaming events via *on_event*.

        on_event receives dicts in the same format as the WS protocol:
          {"type": "intent", "intent": ..., "session_id": ...}
          {"type": "thinking"}
          {"type": "agent_start", "agent": ..., "label": ..., "session_id": ...}
          {"type": "agent_done",  "agent": ..., "session_id": ...}
          {"type": "reply",       "content": ..., "sources": [...], "session_id": ...}
          {"type": "result",      ...full research result..., "session_id": ...}
          {"type": "error",       "content": ..., "session_id": ...}
        """
        async def emit(payload: Dict) -> None:
            if on_event:
                await on_event(payload)

        intent = self.classify(query)
        logger.info(f"[{session_id[:8]}] intent={intent!r}  query={query[:80]!r}")
        await emit({"type": "intent", "intent": intent, "session_id": session_id})

        try:
            if intent == "simple":
                return await self._handle_simple(query, session_id, emit)
            elif intent == "meta":
                return await self._handle_meta(query, session_id, emit)
            elif intent == "document":
                return await self._handle_document(query, session_id, emit)
            else:
                return await self._handle_complex(query, session_id, emit)
        except Exception as exc:
            logger.error(f"[{session_id[:8]}] SmartOrchestrator error: {exc}", exc_info=True)
            await emit({"type": "error", "content": str(exc), "session_id": session_id})
            return {"status": "error", "error": str(exc)}

    # ── Path 1: Simple — LLM only ─────────────────────────────────────────────

    async def _handle_simple(self, query: str, session_id: str, emit) -> Dict:
        logger.info(f"[{session_id[:8]}] PATH simple — LLM only")
        await emit({"type": "thinking"})

        prompt = _SIMPLE_PROMPT.format(question=query)
        response = await asyncio.to_thread(self.llm.invoke, prompt)
        answer = response.content if hasattr(response, "content") else str(response)

        logger.info(f"[{session_id[:8]}] simple reply: {len(answer)} chars")
        await emit({"type": "reply", "content": answer, "sources": [], "session_id": session_id})
        return {"status": "ok", "intent": "simple", "answer": answer}

    # ── Path 1.5: Meta — inventory-only (no retrieval) ────────────────────────

    async def _handle_meta(self, query: str, session_id: str, emit) -> Dict:
        """
        Answer questions ABOUT the knowledge base itself (count, listing).

        Skips retrieval entirely — retrieval returns *chunks*, and chunks never
        equal documents. Uses the authoritative filesystem inventory only.
        """
        logger.info(f"[{session_id[:8]}] PATH meta — inventory only")
        await emit({"type": "thinking"})

        inventory_names = await asyncio.to_thread(_get_doc_inventory)
        doc_count = len(inventory_names)

        if inventory_names:
            inventory_text = "\n".join(
                f"  {i}. {name}" for i, name in enumerate(inventory_names, 1)
            )
        else:
            inventory_text = "  (no documents indexed yet)"

        prompt = _META_PROMPT.format(
            doc_count=doc_count,
            doc_inventory=inventory_text,
            question=query,
        )
        response = await asyncio.to_thread(self.llm.invoke, prompt)
        answer = response.content if hasattr(response, "content") else str(response)

        # Expose inventory as "sources" so the frontend shows grouped files
        sources = [
            {
                "title": name,
                "source_type": "knowledge_base",
                "content": "",
                "relevance_score": 1.0,
            }
            for name in inventory_names
        ]

        logger.info(f"[{session_id[:8]}] meta reply: {doc_count} docs, {len(answer)} chars")
        await emit({
            "type": "reply",
            "content": answer,
            "sources": sources,
            "session_id": session_id,
        })
        return {
            "status": "ok",
            "intent": "meta",
            "answer": answer,
            "doc_count": doc_count,
            "documents": inventory_names,
        }

    # ── Path 2: Document — RAG + LLM synthesis ───────────────────────────────

    async def _handle_document(self, query: str, session_id: str, emit) -> Dict:
        logger.info(f"[{session_id[:8]}] PATH document — RAG retrieval")
        await emit({"type": "thinking"})

        # ── Document inventory (always injected so LLM knows ALL docs) ──────
        inventory_names = await asyncio.to_thread(_get_doc_inventory)
        if inventory_names:
            inventory_text = "\n".join(
                f"  {i}. {name}" for i, name in enumerate(inventory_names, 1)
            )
        else:
            inventory_text = "  (no documents indexed yet)"
        logger.info(f"[{session_id[:8]}] inventory: {len(inventory_names)} docs")

        # ── Retrieve relevant chunks ─────────────────────────────────────────
        sources: List[Dict[str, Any]] = []
        if self.retriever is None:
            logger.warning(f"[{session_id[:8]}] No retriever — using inventory only")
            context = "(Full-text search unavailable — retriever not loaded.)"
        else:
            raw_docs = await asyncio.to_thread(self.retriever.retrieve_documents_only, query)
            logger.info(f"[{session_id[:8]}] Retrieved {len(raw_docs)} chunks")

            if not raw_docs:
                context = "(No matching excerpts found for this query.)"
            else:
                context_parts: List[str] = []
                # Dedupe sources by filename while keeping order + best score
                seen: Dict[str, Dict[str, Any]] = {}
                for i, doc in enumerate(raw_docs, 1):
                    src_name = (
                        doc.metadata.get("filename")
                        or Path(doc.metadata.get("source", "")).name
                        or f"doc-{i}"
                    )
                    snippet = doc.page_content[:1200].strip()
                    context_parts.append(f"[Source {i}: {src_name}]\n{snippet}")

                    score = float(doc.metadata.get("score", 0.0))
                    if src_name in seen:
                        seen[src_name]["chunk_count"] += 1
                        if score > seen[src_name]["relevance_score"]:
                            seen[src_name]["relevance_score"] = score
                    else:
                        seen[src_name] = {
                            "title": src_name,
                            "source_type": "knowledge_base",
                            "content": doc.page_content[:400],
                            "relevance_score": score,
                            "chunk_count": 1,
                        }
                    logger.debug(f"  chunk[{i}] {src_name} — {len(doc.page_content)} chars")

                context = "\n\n".join(context_parts)
                sources = list(seen.values())
                logger.info(
                    f"[{session_id[:8]}] {len(raw_docs)} chunks from "
                    f"{len(sources)} distinct documents"
                )

        # ── Synthesise ───────────────────────────────────────────────────────
        prompt = _DOC_PROMPT.format(
            doc_count=len(inventory_names),
            doc_inventory=inventory_text,
            context=context,
            question=query,
        )
        response = await asyncio.to_thread(self.llm.invoke, prompt)
        answer = response.content if hasattr(response, "content") else str(response)

        logger.info(f"[{session_id[:8]}] document reply: {len(answer)} chars, {len(sources)} sources")
        await emit({
            "type": "reply",
            "content": answer,
            "sources": sources,
            "session_id": session_id,
        })
        return {"status": "ok", "intent": "document", "answer": answer, "sources": sources}

    # ── Path 3: Complex — full 5-agent pipeline ───────────────────────────────

    async def _handle_complex(self, query: str, session_id: str, emit) -> Dict:
        logger.info(f"[{session_id[:8]}] PATH complex — multi-agent pipeline")

        if self.agent_orchestrator is None:
            logger.warning(f"[{session_id[:8]}] No agent_orchestrator — downgrading to document")
            return await self._handle_document(query, session_id, emit)

        loop = asyncio.get_running_loop()
        orc = self.agent_orchestrator

        # Agent display metadata
        AGENT_META = {
            "research":     {"label": "🔍 Researching…"},
            "analyst":      {"label": "📊 Analysing…"},
            "fact_checker": {"label": "✅ Fact-checking…"},
            "visualizer":   {"label": "📈 Visualising…"},
            "writer":       {"label": "✍️ Writing report…"},
        }

        # Patch agent node methods to emit live progress events
        original_fns: Dict[str, Any] = {}
        for name in AGENT_META:
            fn_name = f"_run_{name}"
            if hasattr(orc, fn_name):
                original_fns[name] = getattr(orc, fn_name)

        def _make_wrapper(agent_name: str, original_fn):
            meta = AGENT_META[agent_name]
            def wrapper(state):
                asyncio.run_coroutine_threadsafe(
                    emit({"type": "agent_start", "agent": agent_name,
                          "label": meta["label"], "session_id": session_id}),
                    loop,
                )
                try:
                    result = original_fn(state)
                    asyncio.run_coroutine_threadsafe(
                        emit({"type": "agent_done", "agent": agent_name,
                              "session_id": session_id}),
                        loop,
                    )
                    return result
                except Exception as exc:
                    asyncio.run_coroutine_threadsafe(
                        emit({"type": "agent_failed", "agent": agent_name,
                              "error": str(exc), "session_id": session_id}),
                        loop,
                    )
                    raise
            return wrapper

        for name, fn in original_fns.items():
            setattr(orc, f"_run_{name}", _make_wrapper(name, fn))

        try:
            final_state = await loop.run_in_executor(
                None,
                lambda: orc.run(query, session_id=session_id),
            )

            from src.core.ingest import _sanitize_for_json as _sanitize
            report_data   = _sanitize((final_state.get("report") or {}).get("result", {}))
            research_data = _sanitize((final_state.get("research_results") or {}).get("result", {}))
            analysis_data = _sanitize((final_state.get("analysis_results") or {}).get("result", {}))
            fact_data     = _sanitize((final_state.get("fact_check_results") or {}).get("result", {}))
            cost          = final_state.get("cost_summary", {})

            await emit({
                "type": "result",
                "session_id": session_id,
                "status": final_state.get("status", "completed"),
                "report": report_data,
                "research": research_data,
                "analysis": analysis_data,
                "fact_check": fact_data,
                "cost_summary": cost,
            })
            return {"status": "ok", "intent": "complex", "final_state": final_state}

        finally:
            # Restore original methods
            for name, fn in original_fns.items():
                setattr(orc, f"_run_{name}", fn)


# ──────────────────────────────────────────────────────────────────────────────
# Classification test suite
# ──────────────────────────────────────────────────────────────────────────────

def _run_tests():
    """Quick smoke-test — run with:  python -m src.orchestrator.smart_orchestrator"""
    orc = SmartOrchestrator(llm=None, retriever=None, agent_orchestrator=None)

    cases = [
        # (query, expected_type)
        # ── Simple
        ("Hi, how are you?",                                 "simple"),
        ("Hello!",                                           "simple"),
        ("Thanks",                                           "simple"),
        ("What time is it?",                                 "simple"),
        # ── Meta (inventory queries)
        ("How many documents do you have?",                  "meta"),
        ("How many docs are uploaded?",                      "meta"),
        ("List all documents",                               "meta"),
        ("What files are available?",                        "meta"),
        ("Show me all uploads",                              "meta"),
        ("Berapa banyak dokumen?",                           "meta"),
        ("Daftar dokumen",                                   "meta"),
        # ── Document
        ("What is BCA revenue 2024?",                        "document"),
        ("BCA total profit last year",                       "document"),
        ("How many employees does Tokopedia have?",          "document"),
        ("What is Mandiri net income 2023?",                 "document"),
        ("Shopee market share in Indonesia",                 "document"),
        ("Who is the CEO of Gojek?",                        "document"),
        ("BRI annual report summary",                        "document"),
        ("What is GoPay total transaction value?",           "document"),
        ("Berapa pendapatan BCA tahun 2024?",                "document"),
        ("Dana jumlah pengguna aktif",                       "document"),
        # ── Complex
        ("Analyze BCA vs Mandiri financial performance",     "complex"),
        ("Compare Tokopedia and Shopee market strategies",   "complex"),
        ("Write a comprehensive report on Indonesian fintech ecosystem",  "complex"),
        ("What are the key trends in Indonesian digital banking?",        "complex"),
        ("Give me a deep dive into GoTo's competitive position",          "complex"),
        ("Evaluate BCA growth strategy and future outlook",               "complex"),
        ("Compare BNI BRI BCA profitability and market share 2024",       "complex"),
    ]

    passed = 0
    failed = 0
    for query, expected in cases:
        result = orc.classify(query)
        ok = result == expected
        status = "✅" if ok else "❌"
        if ok:
            passed += 1
        else:
            failed += 1
        print(f"{status} [{expected:8s} → {result:8s}]  {query}")

    print(f"\n{'─'*60}")
    print(f"Results: {passed}/{len(cases)} passed  ({failed} failed)")
    return failed == 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.DEBUG)
    success = _run_tests()
    raise SystemExit(0 if success else 1)
