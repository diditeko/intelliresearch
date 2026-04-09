"""
Document Upload Routes

POST /api/v1/documents/upload    — upload PDF/CSV/TXT for RAG ingestion
GET  /api/v1/documents           — list uploaded documents
GET  /api/v1/documents/status    — ingestion status for recent uploads
"""

import logging
import os
import shutil
import threading
from datetime import datetime
from pathlib import Path
from typing import Dict, List

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from src.utils.file_handler import ensure_dir, get_file_checksum, list_report_files
from src.utils.validators import validate_output_format

logger = logging.getLogger(__name__)
router = APIRouter()

# In-memory ingest status store  {filename: {status, chunks, error, started_at, finished_at}}
_ingest_status: Dict[str, dict] = {}
_status_lock = threading.Lock()


def _run_ingest(file_path: Path) -> None:
    """Background task: ingest file and update status dict."""
    name = file_path.name
    with _status_lock:
        _ingest_status[name] = {
            "filename": name,
            "status": "indexing",
            "started_at": datetime.utcnow().isoformat(),
        }
    try:
        from src.core.ingest import ingest_file
        result = ingest_file(file_path)
        with _status_lock:
            _ingest_status[name].update({
                "status": result["status"],
                "chunks": result.get("chunks"),
                "error": result.get("reason"),
                "finished_at": datetime.utcnow().isoformat(),
            })
    except Exception as exc:
        with _status_lock:
            _ingest_status[name].update({
                "status": "error",
                "error": str(exc),
                "finished_at": datetime.utcnow().isoformat(),
            })

# Accepted MIME types and extensions
ALLOWED_EXTENSIONS = {".pdf", ".csv", ".tsv", ".xlsx", ".txt", ".md"}
UPLOAD_DIR = "data/documents"

ensure_dir(UPLOAD_DIR)


# ---------------------------------------------------------------------------
# POST /documents/upload
# ---------------------------------------------------------------------------

@router.get(
    "/documents/status",
    summary="Ingestion status for recently uploaded documents",
)
async def ingest_status():
    with _status_lock:
        return {"statuses": list(_ingest_status.values())}


@router.post(
    "/documents/upload",
    status_code=201,
    summary="Upload documents for RAG ingestion",
)
async def upload_documents(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = File(..., description="One or more files to upload"),
):
    """
    Upload documents (PDF, CSV, XLSX, TXT, MD) into `data/documents/`.

    These files are available for RAG pipeline processing.
    After upload, re-run the parsing pipeline (`src/Rag/parsing.py`)
    to index the new content.

    **Accepted formats:** PDF, CSV, TSV, XLSX, TXT, Markdown
    """
    if not files:
        raise HTTPException(status_code=400, detail="No files provided")

    results = []

    for upload in files:
        filename = upload.filename or "unnamed"
        ext = Path(filename).suffix.lower()

        # Validate extension
        if ext not in ALLOWED_EXTENSIONS:
            results.append({
                "filename": filename,
                "status": "rejected",
                "reason": f"Unsupported file type '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}",
            })
            continue

        # Save to disk
        dest_path = Path(UPLOAD_DIR) / filename
        # Avoid overwriting — prefix with counter if exists
        counter = 1
        while dest_path.exists():
            dest_path = Path(UPLOAD_DIR) / f"{Path(filename).stem}_{counter}{ext}"
            counter += 1

        try:
            with open(dest_path, "wb") as f:
                shutil.copyfileobj(upload.file, f)

            file_size = dest_path.stat().st_size
            checksum = get_file_checksum(dest_path)

            results.append({
                "filename": dest_path.name,
                "original_filename": filename,
                "path": str(dest_path.resolve()),
                "size_bytes": file_size,
                "checksum_sha256": checksum,
                "status": "uploaded",
            })
            logger.info(f"Uploaded: {dest_path.name} ({file_size} bytes)")
            # Kick off RAG ingestion in the background
            background_tasks.add_task(_run_ingest, dest_path)

        except Exception as e:
            logger.error(f"Failed to save '{filename}': {e}")
            results.append({
                "filename": filename,
                "status": "error",
                "reason": str(e),
            })
        finally:
            await upload.close()

    uploaded_count = sum(1 for r in results if r["status"] == "uploaded")

    if uploaded_count == 0 and results:
        raise HTTPException(
            status_code=400,
            detail={"message": "No files were uploaded successfully", "results": results},
        )

    return {
        "uploaded": uploaded_count,
        "total": len(files),
        "results": results,
    }


# ---------------------------------------------------------------------------
# GET /documents
# ---------------------------------------------------------------------------

@router.get(
    "/documents",
    summary="List uploaded documents",
)
async def list_documents():
    """
    List all documents in the `data/documents/` upload directory.
    """
    docs_path = Path(UPLOAD_DIR)
    if not docs_path.exists():
        return {"total": 0, "documents": []}

    documents = []
    for f in sorted(docs_path.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if not f.is_file():
            continue
        if f.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue

        stat = f.stat()
        documents.append({
            "filename": f.name,
            "path": str(f.resolve()),
            "extension": f.suffix.lower(),
            "size_bytes": stat.st_size,
            "size_kb": round(stat.st_size / 1024, 1),
        })

    return {"total": len(documents), "documents": documents}


# ---------------------------------------------------------------------------
# DELETE /documents/{filename}
# ---------------------------------------------------------------------------

@router.delete(
    "/documents/{filename}",
    status_code=204,
    summary="Delete an uploaded document",
)
async def delete_document(filename: str):
    """
    Delete a document from the upload directory.
    The filename must match exactly (including extension).
    """
    # Safety: prevent path traversal
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")

    file_path = Path(UPLOAD_DIR) / filename
    if not file_path.exists():
        raise HTTPException(status_code=404, detail=f"File '{filename}' not found")

    file_path.unlink()
    logger.info(f"Deleted document: {filename}")
