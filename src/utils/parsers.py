"""
Output Parsers

Utility functions for parsing LLM text output into structured Python types.
Used by agents that need to extract JSON, lists, or key-value pairs
from free-form LLM responses.

Usage:
    from src.utils.parsers import extract_json, parse_numbered_list

    data = extract_json(llm_response)           # {"datasets": [...]}
    items = parse_numbered_list(llm_response)    # ["item1", "item2"]
"""

import json
import re
import logging
from typing import Any, Dict, List, Optional, Union

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# JSON extraction
# ---------------------------------------------------------------------------

def extract_json(text: str) -> Optional[Union[Dict, List]]:
    """
    Extract and parse JSON from LLM response text.

    Handles common LLM formatting patterns:
    1. ```json ... ``` fenced blocks
    2. ``` ... ``` generic fenced blocks
    3. Raw JSON starting with { or [

    Args:
        text: Raw LLM response string

    Returns:
        Parsed Python dict/list, or None if no valid JSON found
    """
    if not text:
        return None

    # Strategy 1: ```json ... ``` block
    match = re.search(r"```json\s*([\s\S]*?)```", text, re.IGNORECASE)
    if match:
        candidate = match.group(1).strip()
        result = _try_parse_json(candidate)
        if result is not None:
            return result

    # Strategy 2: ``` ... ``` block (without language tag)
    match = re.search(r"```\s*([\s\S]*?)```", text)
    if match:
        candidate = match.group(1).strip()
        result = _try_parse_json(candidate)
        if result is not None:
            return result

    # Strategy 3: Find the outermost { } or [ ] in the raw text
    for start_char, end_char in [('{', '}'), ('[', ']')]:
        start = text.find(start_char)
        end = text.rfind(end_char)
        if start != -1 and end > start:
            candidate = text[start:end + 1]
            result = _try_parse_json(candidate)
            if result is not None:
                return result

    logger.debug("extract_json: no valid JSON found in response")
    return None


def _try_parse_json(text: str) -> Optional[Any]:
    """Try to parse a string as JSON, return None on failure."""
    try:
        return json.loads(text)
    except (json.JSONDecodeError, ValueError):
        return None


# ---------------------------------------------------------------------------
# List parsers
# ---------------------------------------------------------------------------

def parse_numbered_list(text: str, min_length: int = 10) -> List[str]:
    """
    Parse a numbered list from LLM output.

    Handles formats like:
        1. Item one
        2. Item two
        1) Item one
        1 - Item one

    Args:
        text: LLM response text
        min_length: Minimum character length per item to include

    Returns:
        List of cleaned item strings
    """
    pattern = re.compile(r"^\s*\d+[\.\):\-]\s+(.+)", re.MULTILINE)
    matches = pattern.findall(text)
    return [m.strip() for m in matches if len(m.strip()) >= min_length]


def parse_bullet_list(text: str, min_length: int = 10) -> List[str]:
    """
    Parse a bullet/dash list from LLM output.

    Handles: - item, * item, • item

    Args:
        text: LLM response text
        min_length: Minimum character length per item

    Returns:
        List of cleaned item strings
    """
    pattern = re.compile(r"^\s*[-*•]\s+(.+)", re.MULTILINE)
    matches = pattern.findall(text)
    return [m.strip() for m in matches if len(m.strip()) >= min_length]


def parse_any_list(text: str, min_length: int = 10) -> List[str]:
    """
    Try numbered list first, then bullet list, then split by newlines.
    Returns the first non-empty result.

    Args:
        text: LLM response text
        min_length: Minimum item length

    Returns:
        List of strings
    """
    result = parse_numbered_list(text, min_length)
    if result:
        return result

    result = parse_bullet_list(text, min_length)
    if result:
        return result

    # Fallback: split by newlines, filter short/empty lines
    lines = [line.strip() for line in text.split("\n")]
    return [line for line in lines if len(line) >= min_length]


# ---------------------------------------------------------------------------
# Key-value extraction
# ---------------------------------------------------------------------------

def parse_key_value_block(text: str) -> Dict[str, str]:
    """
    Parse a key: value block from LLM output.

    Example input:
        VERDICT: VERIFIED
        CONFIDENCE: 0.85
        EXPLANATION: The claim is supported by...

    Returns:
        {"verdict": "VERIFIED", "confidence": "0.85", ...}
    """
    result = {}
    pattern = re.compile(r"^([A-Z_]+)\s*:\s*(.+)", re.MULTILINE)
    for match in pattern.finditer(text):
        key = match.group(1).strip().lower()
        value = match.group(2).strip()
        result[key] = value
    return result


# ---------------------------------------------------------------------------
# Numeric extraction
# ---------------------------------------------------------------------------

def extract_float(text: str, default: float = 0.0) -> float:
    """
    Extract the first float/int from a string.

    Useful for parsing LLM confidence scores like "Confidence: 0.87".

    Args:
        text: String containing a number
        default: Return value if no number found

    Returns:
        Extracted float, or default
    """
    match = re.search(r"[-+]?\d*\.?\d+", text)
    if match:
        try:
            return float(match.group())
        except ValueError:
            pass
    return default


def normalize_score(value: float) -> float:
    """
    Normalize a score to [0.0, 1.0].
    Handles percentage-style values (e.g. 85 → 0.85).
    """
    if value > 1.0:
        return min(value / 100.0, 1.0)
    return max(0.0, min(1.0, value))


# ---------------------------------------------------------------------------
# Markdown helpers
# ---------------------------------------------------------------------------

def strip_markdown(text: str) -> str:
    """
    Remove basic markdown syntax for plain-text output.
    Handles: headers (#), bold (**), italic (*/_), code (`) and links.
    """
    # Remove headers
    text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)
    # Remove bold/italic
    text = re.sub(r"\*{1,3}(.+?)\*{1,3}", r"\1", text)
    text = re.sub(r"_{1,3}(.+?)_{1,3}", r"\1", text)
    # Remove inline code
    text = re.sub(r"`(.+?)`", r"\1", text)
    # Remove links [text](url) → text
    text = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", text)
    # Remove horizontal rules
    text = re.sub(r"^[-*_]{3,}\s*$", "", text, flags=re.MULTILINE)
    return text.strip()


def extract_section(text: str, heading: str) -> Optional[str]:
    """
    Extract content under a specific markdown heading.

    Args:
        text: Full markdown document
        heading: Heading text to search for (case-insensitive)

    Returns:
        Section content string, or None if not found
    """
    pattern = re.compile(
        r"^#+\s+" + re.escape(heading) + r"\s*\n([\s\S]*?)(?=^#+\s|\Z)",
        re.MULTILINE | re.IGNORECASE,
    )
    match = pattern.search(text)
    return match.group(1).strip() if match else None
