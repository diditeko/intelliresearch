"""
Date / Time Utilities

Thin helpers for consistent datetime handling across the platform.
All timestamps stored in the DB are UTC-aware.

Usage:
    from src.utils.date_utils import now_utc, format_dt, elapsed_seconds
"""

from datetime import datetime, timezone, timedelta
from typing import Optional


def now_utc() -> datetime:
    """Return the current UTC datetime (timezone-aware)."""
    return datetime.now(tz=timezone.utc)


def format_dt(dt: Optional[datetime], fmt: str = "%Y-%m-%d %H:%M:%S UTC") -> str:
    """
    Format a datetime object as a human-readable string.

    Args:
        dt: datetime to format (None returns "N/A")
        fmt: strftime format string

    Returns:
        Formatted string
    """
    if dt is None:
        return "N/A"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.strftime(fmt)


def format_iso(dt: Optional[datetime]) -> Optional[str]:
    """
    Format datetime as ISO 8601 string with UTC timezone.
    Returns None if dt is None.
    """
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def elapsed_seconds(start: datetime) -> float:
    """
    Compute elapsed seconds since start.

    Args:
        start: Start datetime (naive or aware)

    Returns:
        Elapsed seconds as float
    """
    now = datetime.now(tz=timezone.utc)
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    return (now - start).total_seconds()


def elapsed_human(start: datetime) -> str:
    """
    Return a human-readable elapsed time string.

    Examples: "2s", "1m 30s", "5m 12s"
    """
    total = int(elapsed_seconds(start))
    minutes, seconds = divmod(total, 60)
    if minutes:
        return f"{minutes}m {seconds}s"
    return f"{seconds}s"


def from_iso(iso_str: str) -> datetime:
    """
    Parse an ISO 8601 string into a timezone-aware datetime.

    Args:
        iso_str: ISO 8601 string (e.g. "2024-01-15T10:30:00+00:00")

    Returns:
        UTC-aware datetime
    """
    dt = datetime.fromisoformat(iso_str)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def seconds_to_human(seconds: float) -> str:
    """
    Convert a duration in seconds to a readable string.

    Examples: "45s", "3m 12s", "1h 5m"
    """
    total = int(seconds)
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)

    if hours:
        return f"{hours}h {minutes}m"
    if minutes:
        return f"{minutes}m {secs}s"
    return f"{secs}s"
