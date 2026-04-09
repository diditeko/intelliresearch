"""
Document Ingestion Pipeline

Extracts text from an uploaded file, chunks it, and adds it to the
live Qdrant + BM25 indices so it is immediately searchable.

Supported: PDF, CSV, TSV, XLSX, TXT, MD
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

logger = logging.getLogger(__name__)

CHUNK_SIZE = 2048


def _sanitize_for_json(obj: Any) -> Any:
    """Recursively make *obj* JSON-serializable (numpy, datetime, bytes, etc.)."""
    from datetime import datetime, date
    try:
        import numpy as np
        if isinstance(obj, np.floating): return float(obj)
        if isinstance(obj, np.integer): return int(obj)
        if isinstance(obj, np.ndarray): return obj.tolist()
    except ImportError:
        pass
    if isinstance(obj, (datetime, date)): return obj.isoformat()
    if isinstance(obj, dict): return {k: _sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list): return [_sanitize_for_json(v) for v in obj]
    if isinstance(obj, (bytes, set, frozenset)): return str(obj)
    return obj
CHUNK_OVERLAP = 128
PROCESSED_DIR = Path("data/processed")


# ---------------------------------------------------------------------------
# Text extraction helpers
# ---------------------------------------------------------------------------

def _extract_pdf(file_path: Path) -> str:
    from src.tools.pdf_processor import PDFProcessorTool
    result = PDFProcessorTool().process(str(file_path))
    text = result.get("text", "")
    if not text:
        raise ValueError(f"No text extracted from {file_path.name}")
    return text


def _extract_tabular(file_path: Path) -> str:
    from src.tools.csv_processor import CSVProcessorTool
    result = CSVProcessorTool().process(str(file_path))
    lines: list[str] = [f"# {file_path.name}\n"]
    if result.get("columns"):
        lines.append("## Columns\n" + ", ".join(str(c) for c in result["columns"]) + "\n")
    if result.get("summary"):
        lines.append("## Summary\n" + str(result["summary"]) + "\n")
    if result.get("records"):
        lines.append("## Data\n")
        for row in result["records"][:200]:
            lines.append(str(row))
    return "\n".join(lines)


def _extract_text(file_path: Path) -> str:
    return file_path.read_text(encoding="utf-8", errors="replace")


def _extract(file_path: Path) -> str:
    ext = file_path.suffix.lower()
    if ext == ".pdf":
        return _extract_pdf(file_path)
    if ext in (".csv", ".tsv", ".xlsx", ".xls"):
        return _extract_tabular(file_path)
    if ext in (".txt", ".md"):
        return _extract_text(file_path)
    raise ValueError(f"Unsupported extension: {ext}")


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def ingest_file(file_path: Path | str, retriever=None) -> dict[str, Any]:
    """
    Extract, chunk, and index ``file_path`` into the live RAG store.

    Args:
        file_path: Path to the uploaded file (already saved to disk).
        retriever:  HybridRetriever singleton.  If None, fetched from
                    ``api.dependencies.get_orchestrator().retriever``.

    Returns:
        dict with keys: status ("ok" | "error"), filename, chunks, reason
    """
    file_path = Path(file_path)
    try:
        logger.info(f"Ingesting: {file_path.name}")

        # 1. Extract text
        text = _extract(file_path)

        # 2. Persist processed markdown so future restarts include this doc
        PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
        processed_path = PROCESSED_DIR / f"{file_path.stem}.md"
        processed_path.write_text(text, encoding="utf-8")

        # 3. Chunk
        doc = Document(
            page_content=text,
            metadata={"source": str(processed_path), "filename": file_path.name},
        )
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
        )
        chunks = splitter.split_documents([doc])
        if not chunks:
            return {"status": "error", "filename": file_path.name, "reason": "Empty document"}

        # 4. Add to live retriever (reuse the already-open Qdrant client)
        # NEVER open a second Qdrant client — local Qdrant allows only one at a time.
        if retriever is None:
            try:
                from api.dependencies import get_orchestrator
                retriever = get_orchestrator().retriever
            except Exception:
                retriever = None

        if retriever is not None and hasattr(retriever, "add_documents"):
            retriever.add_documents(chunks)
            logger.info(f"Added {len(chunks)} chunks via HybridRetriever.add_documents")
        elif retriever is not None and hasattr(retriever, "qdrant_store"):
            # Retriever exists but add_documents not present (old instance) — use store directly
            retriever.qdrant_store.add_documents(chunks)
            logger.info(f"Added {len(chunks)} chunks directly to qdrant_store")
        else:
            # No live retriever at all — processed file is saved to disk and will be
            # picked up by Qdrant + BM25 on the next server restart.
            logger.warning(
                f"No live retriever available. {file_path.name} saved to data/processed/ "
                "and will be indexed on next restart."
            )

        logger.info(f"Ingested {file_path.name}: {len(chunks)} chunks")
        return {"status": "ok", "filename": file_path.name, "chunks": len(chunks)}

    except Exception as exc:
        logger.error(f"Ingest failed for {file_path.name}: {exc}", exc_info=True)
        return {"status": "error", "filename": file_path.name, "reason": str(exc)}
