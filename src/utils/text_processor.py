"""
Text Processor

Utility functions for cleaning, truncating, and preparing text.
Used by agents and services to normalize content before passing to LLMs.

Usage:
    from src.utils.text_processor import truncate, clean_whitespace, estimate_tokens
"""

import re
import unicodedata
from typing import List, Optional


# ---------------------------------------------------------------------------
# Truncation
# ---------------------------------------------------------------------------

def truncate(text: str, max_chars: int, suffix: str = "...") -> str:
    """
    Truncate text to max_chars, appending suffix if cut.

    Prefers to cut at a sentence boundary ('. ') within the last 20% of
    the limit to avoid cutting mid-sentence.

    Args:
        text: Input text
        max_chars: Maximum character count (including suffix)
        suffix: Appended when truncated

    Returns:
        Truncated (or original) text
    """
    if not text or len(text) <= max_chars:
        return text

    hard_limit = max_chars - len(suffix)
    candidate = text[:hard_limit]

    # Try to cut at the last sentence boundary in the final 20%
    search_start = int(hard_limit * 0.80)
    last_period = candidate.rfind(". ", search_start)
    if last_period > search_start:
        candidate = candidate[: last_period + 1]

    return candidate + suffix


def truncate_list(items: List[str], max_items: int) -> List[str]:
    """Return at most max_items from a list."""
    return items[:max_items]


# ---------------------------------------------------------------------------
# Whitespace / cleaning
# ---------------------------------------------------------------------------

def clean_whitespace(text: str) -> str:
    """
    Normalize whitespace:
    - Collapse multiple spaces into one
    - Collapse 3+ consecutive newlines into 2
    - Strip leading/trailing whitespace
    """
    if not text:
        return ""
    # Collapse runs of spaces (not newlines)
    text = re.sub(r"[^\S\n]+", " ", text)
    # Collapse 3+ newlines to 2
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def remove_control_characters(text: str) -> str:
    """Remove non-printable / control characters (except newline and tab)."""
    return "".join(
        c for c in text
        if c in ("\n", "\t") or not unicodedata.category(c).startswith("C")
    )


def normalize_unicode(text: str) -> str:
    """Normalize unicode to NFC form (composed characters)."""
    return unicodedata.normalize("NFC", text)


def clean_text(text: str) -> str:
    """
    Full cleaning pipeline: remove control chars, normalize unicode,
    clean whitespace.
    """
    text = remove_control_characters(text)
    text = normalize_unicode(text)
    text = clean_whitespace(text)
    return text


# ---------------------------------------------------------------------------
# Token estimation
# ---------------------------------------------------------------------------

def estimate_tokens(text: str) -> int:
    """
    Rough token count estimate for Claude (≈ 4 chars per token).

    Not exact — use for budget checks, not billing.

    Args:
        text: Input text

    Returns:
        Estimated token count
    """
    if not text:
        return 0
    return max(1, len(text) // 4)


def fits_in_context(text: str, max_tokens: int = 100_000) -> bool:
    """
    Check whether text approximately fits within a token budget.

    Args:
        text: Text to check
        max_tokens: Token limit (default: 100K — Claude Sonnet context)

    Returns:
        True if estimated tokens <= max_tokens
    """
    return estimate_tokens(text) <= max_tokens


# ---------------------------------------------------------------------------
# Summarization helpers
# ---------------------------------------------------------------------------

def join_items(items: List[str], separator: str = "\n", prefix: str = "- ") -> str:
    """
    Join a list of strings into a formatted block.

    Args:
        items: List of strings
        separator: Line separator
        prefix: Prefix for each item (e.g. "- " for bullets)

    Returns:
        Formatted multi-line string
    """
    if not items:
        return ""
    return separator.join(f"{prefix}{item}" for item in items)


def build_context_block(
    sections: dict,
    max_chars_per_section: int = 500,
) -> str:
    """
    Build a formatted context block from a dict of named sections.

    Args:
        sections: {"Research Summary": "...", "Key Findings": "..."}
        max_chars_per_section: Truncate each section to this length

    Returns:
        Formatted string ready to inject into a prompt
    """
    parts = []
    for heading, content in sections.items():
        if content:
            body = truncate(str(content), max_chars_per_section)
            parts.append(f"### {heading}\n{body}")
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Keyword / relevance helpers
# ---------------------------------------------------------------------------

def count_keyword_matches(text: str, keywords: List[str]) -> int:
    """Count how many keywords appear in the text (case-insensitive)."""
    text_lower = text.lower()
    return sum(1 for kw in keywords if kw.lower() in text_lower)


def relevance_score(text: str, query: str) -> float:
    """
    Simple term-overlap relevance score between text and query.
    Range: 0.0 – 1.0

    Args:
        text: Document text
        query: Query string

    Returns:
        Fraction of query terms found in text
    """
    if not text or not query:
        return 0.0

    query_terms = [t for t in query.lower().split() if len(t) > 2]
    if not query_terms:
        return 0.0

    text_lower = text.lower()
    matches = sum(1 for term in query_terms if term in text_lower)
    return round(matches / len(query_terms), 3)
