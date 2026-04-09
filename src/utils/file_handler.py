"""
File Handler

Utility functions for saving, reading, and managing report files on disk.
All functions are synchronous — async wrappers belong in the service layer.

Usage:
    from src.utils.file_handler import save_report, read_file, list_report_files
"""

import hashlib
import logging
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)

# Extension map for output formats
FORMAT_EXTENSIONS = {
    "markdown": "md",
    "html": "html",
    "pdf": "pdf",
    "docx": "docx",
}


# ---------------------------------------------------------------------------
# Directory helpers
# ---------------------------------------------------------------------------

def ensure_dir(path: str | Path) -> Path:
    """
    Create directory (and parents) if it doesn't exist.

    Args:
        path: Directory path

    Returns:
        Resolved Path object
    """
    p = Path(path)
    p.mkdir(parents=True, exist_ok=True)
    return p


# ---------------------------------------------------------------------------
# Report save / read
# ---------------------------------------------------------------------------

def save_report(
    content: str,
    output_dir: str,
    output_format: str = "markdown",
    filename: Optional[str] = None,
    session_id: Optional[str] = None,
) -> str:
    """
    Save report content to disk.

    Args:
        content: Report text content
        output_dir: Directory to save into (created if missing)
        output_format: "markdown", "html", "pdf", "docx"
        filename: Base filename without extension (auto-generated if None)
        session_id: Optional session ID to include in filename

    Returns:
        Absolute path to saved file
    """
    ensure_dir(output_dir)

    ext = FORMAT_EXTENSIONS.get(output_format, "md")
    stem = filename or _build_filename(output_format, session_id)
    file_path = Path(output_dir) / f"{stem}.{ext}"

    # Avoid overwriting — append counter if file exists
    counter = 1
    while file_path.exists():
        file_path = Path(output_dir) / f"{stem}_{counter}.{ext}"
        counter += 1

    file_path.write_text(content, encoding="utf-8")
    logger.info(f"Report saved: {file_path} ({len(content)} chars)")
    return str(file_path.resolve())


def read_file(path: str | Path) -> str:
    """
    Read a text file and return its content.

    Raises:
        FileNotFoundError: If path does not exist
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"File not found: {path}")
    return p.read_text(encoding="utf-8")


def delete_file(path: str | Path) -> bool:
    """
    Delete a file if it exists.

    Returns:
        True if deleted, False if not found
    """
    p = Path(path)
    if p.exists() and p.is_file():
        p.unlink()
        logger.info(f"Deleted file: {p}")
        return True
    return False


# ---------------------------------------------------------------------------
# Report listing
# ---------------------------------------------------------------------------

def list_report_files(
    report_dir: str,
    extensions: Optional[List[str]] = None,
) -> List[Dict]:
    """
    List all report files in a directory.

    Args:
        report_dir: Directory to scan
        extensions: Filter by extensions (e.g. [".md", ".html"]).
                    Defaults to all FORMAT_EXTENSIONS.

    Returns:
        List of dicts with: path, filename, format, size_bytes, created_at
    """
    allowed_exts = set(extensions or [f".{e}" for e in FORMAT_EXTENSIONS.values()])
    dir_path = Path(report_dir)

    if not dir_path.exists():
        return []

    reports = []
    for f in sorted(dir_path.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if not f.is_file():
            continue
        if f.suffix.lower() not in allowed_exts:
            continue

        stat = f.stat()
        fmt = _ext_to_format(f.suffix)

        reports.append({
            "path": str(f.resolve()),
            "filename": f.name,
            "format": fmt,
            "size_bytes": stat.st_size,
            "created_at": datetime.fromtimestamp(stat.st_ctime).isoformat(),
            "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        })

    return reports


# ---------------------------------------------------------------------------
# Upload helpers
# ---------------------------------------------------------------------------

def save_uploaded_file(
    source_path: str,
    upload_dir: str,
    rename: bool = True,
) -> str:
    """
    Copy an uploaded file into the upload directory.

    Args:
        source_path: Original file path
        upload_dir: Destination directory
        rename: If True, prefix filename with timestamp to avoid collisions

    Returns:
        Destination path
    """
    ensure_dir(upload_dir)
    src = Path(source_path)

    if rename:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = Path(upload_dir) / f"{ts}_{src.name}"
    else:
        dest = Path(upload_dir) / src.name

    shutil.copy2(src, dest)
    logger.info(f"Uploaded file saved: {dest}")
    return str(dest.resolve())


def get_file_checksum(path: str | Path) -> str:
    """
    Compute SHA-256 checksum of a file.

    Useful for deduplication of uploaded documents.
    """
    sha256 = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _build_filename(output_format: str, session_id: Optional[str]) -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    sid = session_id[:8] if session_id else ""
    parts = ["report", sid, ts]
    return "_".join(p for p in parts if p)


def _ext_to_format(suffix: str) -> str:
    ext_map = {v: k for k, v in FORMAT_EXTENSIONS.items()}
    return ext_map.get(suffix.lstrip(".").lower(), "unknown")
