"""
Intent Classifier — Three-path routing

  simple    → LLM only          (greeting, casual, general knowledge)
  document  → RAG only           (single-doc fact lookup, specific query)
  research  → Multi-agent        (comparison, deep analysis, full report)
"""

from __future__ import annotations

import logging
import re
from typing import Literal

logger = logging.getLogger(__name__)

Intent = Literal["simple", "document", "research"]

# ---------------------------------------------------------------------------
# Pattern groups
# ---------------------------------------------------------------------------

# TYPE 1 — SIMPLE: pure conversation, no knowledge needed
_GREETING_RE = re.compile(
    r"^\s*(hi+|hello+|hey+|howdy|greetings|good\s+(morning|afternoon|evening|day)|"
    r"what'?s up|sup|yo|hiya|thanks?(\s+you)?|bye|goodbye|see\s+ya|ciao|"
    r"how\s+are\s+you|how'?s\s+it\s+going|nice\s+to\s+meet|pleased\s+to)\b",
    re.IGNORECASE,
)

_SIMPLE_ONLY = re.compile(
    r"^\s*(tell\s+me\s+a\s+(joke|story|fun\s+fact)|"
    r"what\s+(time|day|date)\s+is\s+it|"
    r"(translate|how\s+do\s+you\s+say)\b)",
    re.IGNORECASE,
)

# TYPE 3 — RESEARCH: multi-step analysis, comparison, full reports
_RESEARCH_STARTERS = re.compile(
    r"^\s*(research|analyze|analyse|investigate|"
    r"write\s+(me\s+)?(a\s+)?(report|analysis|summary|overview|essay)|"
    r"give\s+me\s+(a\s+)?(deep|full|complete|detailed|comprehensive)|"
    r"compare\s+and\s+contrast|create\s+(a\s+)?(full|detailed|comprehensive)|"
    r"(multi.?agent|end.?to.?end)\s+(analysis|research|report))",
    re.IGNORECASE,
)

_RESEARCH_KEYWORDS = re.compile(
    r"\b(analys[ie]s|analyze|analyse|research|investigate|"
    r"compar(e|ison|ative)|competitive\s+(analysis|landscape|advantage)|"
    r"market\s+(trend|share|size|analysis|outlook)|"
    r"SWOT|strategic|strategy|strengths?\s+and\s+weaknesses?|pros?\s+and\s+cons?|"
    r"deep.?dive|comprehensive|in-depth|multi.?facet|"
    r"forecast|projection|outlook|macroeconomic|"
    r"evaluate|assessment|benchmark|due\s+diligence|"
    r"industry\s+(report|overview|analysis))\b",
    re.IGNORECASE,
)

# TYPE 2 — DOCUMENT: factual queries that benefit from the knowledge base
_DOCUMENT_EXPLICIT = re.compile(
    r"\b(document|file|upload(ed)?|pdf|report|spreadsheet|csv|"
    r"the\s+(attached|provided|given)|"
    r"according\s+to|based\s+on\s+(the|this)|"
    r"in\s+(this|the)\s+(document|file|report|text|data|table|chart))\b",
    re.IGNORECASE,
)

# Factual question starters that typically need grounded knowledge
_FACTUAL_RE = re.compile(
    r"^\s*(what\s+(is|are|was|were|does|did|do)|"
    r"who\s+(is|are|was|were)|"
    r"when\s+(did|was|is|are)|"
    r"where\s+(is|are|was|were)|"
    r"how\s+(much|many|does|do|did|is|are|was|were)|"
    r"which\s+(is|are|was|were)|"
    r"(list|summarize|explain|describe|define|show)\s)",
    re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Classifier
# ---------------------------------------------------------------------------

def classify_intent(message: str, llm=None) -> Intent:
    """
    Classify *message* → simple | document | research.

    Priority order:
      1. Explicit research signals        → research
      2. Greeting / pure chitchat         → simple
      3. Explicit document reference      → document
      4. Long/complex query               → research
      5. LLM tiebreaker (4-19 words)      → simple | document | research
      6. Factual question starters        → document
      7. Default                          → document
    """
    text = message.strip()
    if not text:
        return "simple"

    word_count = len(text.split())

    # 1. Clear research signals (highest priority)
    if _RESEARCH_STARTERS.match(text):
        return "research"
    if _RESEARCH_KEYWORDS.search(text) and word_count >= 6:
        return "research"

    # 2. Pure greeting / chitchat → LLM only
    if _GREETING_RE.match(text) or _SIMPLE_ONLY.match(text):
        return "simple"
    if word_count <= 3 and not _DOCUMENT_EXPLICIT.search(text):
        return "simple"

    # 3. Explicit document reference → RAG
    if _DOCUMENT_EXPLICIT.search(text):
        return "document"

    # 4. Very long query → research
    if word_count >= 20:
        return "research"

    # 5. LLM tiebreaker for medium-length ambiguous messages
    if llm is not None and 4 <= word_count <= 19:
        return _llm_classify(text, llm)

    # 6. Factual question → RAG
    if _FACTUAL_RE.match(text):
        return "document"

    # 7. Default → document (RAG is cheap and adds grounding)
    return "document"


def _llm_classify(message: str, llm) -> Intent:
    prompt = (
        "Classify this user message into exactly one category.\n\n"
        "Categories:\n"
        "  simple    - greeting, casual chat, general knowledge (no documents needed)\n"
        "  document  - factual question answerable from uploaded docs or knowledge base\n"
        "  research  - needs deep analysis, comparison, multi-step report, or trends\n\n"
        f'Message: "{message}"\n\n'
        "Reply with ONLY one word: simple, document, or research."
    )
    try:
        response = llm.invoke(prompt)
        result = (response.content if hasattr(response, "content") else str(response)).strip().lower()
        if result in ("simple", "document", "research"):
            return result  # type: ignore[return-value]
    except Exception as exc:
        logger.warning(f"IntentClassifier LLM fallback failed: {exc}")
    return "document"
