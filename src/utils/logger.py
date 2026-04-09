"""
Centralized Logging Configuration

Provides a single `setup_logging()` call that configures:
- Colored console output (INFO+ by default)
- Rotating file handler (DEBUG+) to logs/app.log
- Per-module logger access via get_logger()

Usage:
    from src.utils.logger import setup_logging, get_logger
    setup_logging()           # call once at app startup
    logger = get_logger(__name__)
"""

import logging
import logging.handlers
import os
import sys
from pathlib import Path
from typing import Optional

# ANSI color codes for terminal output
_COLORS = {
    "DEBUG":    "\033[36m",   # Cyan
    "INFO":     "\033[32m",   # Green
    "WARNING":  "\033[33m",   # Yellow
    "ERROR":    "\033[31m",   # Red
    "CRITICAL": "\033[35m",   # Magenta
    "RESET":    "\033[0m",
}

_LEVEL_MAP = {
    "debug":    logging.DEBUG,
    "info":     logging.INFO,
    "warning":  logging.WARNING,
    "error":    logging.ERROR,
    "critical": logging.CRITICAL,
}


class _ColorFormatter(logging.Formatter):
    """Formatter that adds ANSI color codes based on log level."""

    FMT = "%(asctime)s [%(levelname)-8s] %(name)s — %(message)s"
    DATE_FMT = "%H:%M:%S"

    def format(self, record: logging.LogRecord) -> str:
        color = _COLORS.get(record.levelname, "")
        reset = _COLORS["RESET"]
        levelname_colored = f"{color}{record.levelname}{reset}"

        formatter = logging.Formatter(
            fmt=self.FMT.replace("%(levelname)-8s", f"%(levelname)-8s"),
            datefmt=self.DATE_FMT,
        )
        formatted = formatter.format(record)
        return formatted.replace(record.levelname, levelname_colored, 1)


class _PlainFormatter(logging.Formatter):
    """Plain formatter for file output (no ANSI codes)."""

    FMT = "%(asctime)s [%(levelname)-8s] %(name)s — %(message)s"
    DATE_FMT = "%Y-%m-%d %H:%M:%S"

    def __init__(self):
        super().__init__(fmt=self.FMT, datefmt=self.DATE_FMT)


_configured = False


def setup_logging(
    console_level: str = "INFO",
    file_level: str = "DEBUG",
    log_dir: str = "logs",
    log_file: str = "app.log",
    max_bytes: int = 10 * 1024 * 1024,  # 10 MB
    backup_count: int = 5,
    disable_file: bool = False,
) -> None:
    """
    Configure root logger with console + optional rotating file handler.

    Call once at application startup (idempotent — safe to call multiple times).

    Args:
        console_level: Log level for console ("debug", "info", "warning", "error")
        file_level:    Log level for log file
        log_dir:       Directory for log files (created if missing)
        log_file:      Log filename
        max_bytes:     Max file size before rotation
        backup_count:  Number of rotated backup files to keep
        disable_file:  Set True to suppress file logging (useful in tests)
    """
    global _configured
    if _configured:
        return

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)  # handlers filter individually

    # Remove any existing handlers (avoid duplicate output)
    root.handlers.clear()

    # ---- Console handler ----
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(_LEVEL_MAP.get(console_level.lower(), logging.INFO))
    console_handler.setFormatter(_ColorFormatter())
    root.addHandler(console_handler)

    # ---- Rotating file handler ----
    if not disable_file:
        log_path = Path(log_dir)
        log_path.mkdir(parents=True, exist_ok=True)
        file_handler = logging.handlers.RotatingFileHandler(
            filename=log_path / log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(_LEVEL_MAP.get(file_level.lower(), logging.DEBUG))
        file_handler.setFormatter(_PlainFormatter())
        root.addHandler(file_handler)

    # Silence overly verbose third-party loggers
    for noisy in ("httpx", "httpcore", "urllib3", "openai", "anthropic"):
        logging.getLogger(noisy).setLevel(logging.WARNING)

    _configured = True
    logging.getLogger(__name__).info(
        f"Logging configured — console={console_level.upper()} "
        + (f"file={log_dir}/{log_file}" if not disable_file else "file=disabled")
    )


def get_logger(name: str, level: Optional[str] = None) -> logging.Logger:
    """
    Get a named logger, optionally overriding its level.

    Args:
        name:  Module name (pass __name__)
        level: Optional level override ("debug", "info", etc.)

    Returns:
        Configured Logger instance
    """
    logger = logging.getLogger(name)
    if level:
        logger.setLevel(_LEVEL_MAP.get(level.lower(), logging.INFO))
    return logger
