"""
Input Validators

Pure validation functions used at system boundaries (API input, CLI args).
Each function raises ValueError with a clear message on failure,
or returns True on success — callers decide whether to raise or log.

Usage:
    from src.utils.validators import validate_query, validate_output_format

    try:
        validate_query(user_input)
        validate_output_format(fmt)
    except ValueError as e:
        return {"error": str(e)}, 400
"""

import os
import re
from pathlib import Path
from typing import Optional

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

VALID_OUTPUT_FORMATS = {"markdown", "html", "pdf", "docx"}
VALID_AGENT_NAMES = {"research", "analyst", "writer", "fact_checker", "visualizer"}
VALID_CHART_TYPES = {"bar", "hbar", "line", "pie", "scatter", "area"}
VALID_STATUSES = {"running", "completed", "failed"}
SUPPORTED_FILE_EXTENSIONS = {".pdf", ".csv", ".tsv", ".xlsx", ".xls", ".txt", ".md"}

MIN_QUERY_LENGTH = 5
MAX_QUERY_LENGTH = 2000


# ---------------------------------------------------------------------------
# Query validation
# ---------------------------------------------------------------------------

def validate_query(query: str) -> bool:
    """
    Validate a research query string.

    Raises:
        ValueError: If query is empty, too short, or too long
    """
    if not query or not isinstance(query, str):
        raise ValueError("Query must be a non-empty string")

    query = query.strip()

    if len(query) < MIN_QUERY_LENGTH:
        raise ValueError(
            f"Query too short (minimum {MIN_QUERY_LENGTH} characters). Got: {len(query)}"
        )

    if len(query) > MAX_QUERY_LENGTH:
        raise ValueError(
            f"Query too long (maximum {MAX_QUERY_LENGTH} characters). Got: {len(query)}"
        )

    return True


# ---------------------------------------------------------------------------
# Output format
# ---------------------------------------------------------------------------

def validate_output_format(fmt: str) -> bool:
    """
    Validate report output format.

    Raises:
        ValueError: If format is not one of markdown, html, pdf, docx
    """
    if fmt not in VALID_OUTPUT_FORMATS:
        raise ValueError(
            f"Invalid output format '{fmt}'. Must be one of: {sorted(VALID_OUTPUT_FORMATS)}"
        )
    return True


# ---------------------------------------------------------------------------
# Agent name
# ---------------------------------------------------------------------------

def validate_agent_name(name: str) -> bool:
    """
    Validate an agent name.

    Raises:
        ValueError: If name is not a known agent
    """
    if name not in VALID_AGENT_NAMES:
        raise ValueError(
            f"Unknown agent '{name}'. Must be one of: {sorted(VALID_AGENT_NAMES)}"
        )
    return True


# ---------------------------------------------------------------------------
# File path
# ---------------------------------------------------------------------------

def validate_file_path(
    path: str,
    must_exist: bool = True,
    allowed_extensions: Optional[set] = None,
) -> bool:
    """
    Validate a file path.

    Args:
        path: File path string
        must_exist: If True, file must already exist
        allowed_extensions: Set of lowercase extensions like {".pdf", ".csv"}

    Raises:
        ValueError: On any validation failure
    """
    if not path or not isinstance(path, str):
        raise ValueError("File path must be a non-empty string")

    p = Path(path)

    if must_exist and not p.exists():
        raise ValueError(f"File not found: {path}")

    if must_exist and not p.is_file():
        raise ValueError(f"Path is not a file: {path}")

    if allowed_extensions and p.suffix.lower() not in allowed_extensions:
        raise ValueError(
            f"Unsupported file type '{p.suffix}'. Allowed: {sorted(allowed_extensions)}"
        )

    return True


def validate_upload_file(path: str) -> bool:
    """Validate a user-uploaded document file."""
    return validate_file_path(
        path, must_exist=True, allowed_extensions=SUPPORTED_FILE_EXTENSIONS
    )


# ---------------------------------------------------------------------------
# API key / credentials
# ---------------------------------------------------------------------------

def validate_api_key(key: Optional[str], name: str = "API key") -> bool:
    """
    Validate that an API key is present and non-empty.

    Raises:
        ValueError: If key is missing or empty
    """
    if not key or not key.strip():
        raise ValueError(f"{name} is missing or empty")
    return True


# ---------------------------------------------------------------------------
# UUID
# ---------------------------------------------------------------------------

_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


def validate_uuid(value: str, field_name: str = "id") -> bool:
    """
    Validate a UUID v4 string.

    Raises:
        ValueError: If value is not a valid UUID format
    """
    if not value or not _UUID_RE.match(value):
        raise ValueError(f"'{field_name}' must be a valid UUID. Got: {value!r}")
    return True


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

def validate_pagination(page: int, page_size: int, max_page_size: int = 100) -> bool:
    """
    Validate pagination parameters.

    Raises:
        ValueError: On invalid values
    """
    if page < 1:
        raise ValueError(f"page must be >= 1. Got: {page}")
    if page_size < 1:
        raise ValueError(f"page_size must be >= 1. Got: {page_size}")
    if page_size > max_page_size:
        raise ValueError(f"page_size cannot exceed {max_page_size}. Got: {page_size}")
    return True
