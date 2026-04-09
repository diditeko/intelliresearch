"""
PDF Processor Tool - Extract text and metadata from PDF files

Supports pdfplumber (primary) with PyPDF2 as fallback.
Used by Research Agent to process uploaded documents.

Usage:
    processor = PDFProcessorTool()
    result = processor.process("data/documents/report.pdf")
    results = processor.invoke({"file_path": "report.pdf"})
    results = processor.invoke({"file_paths": ["a.pdf", "b.pdf"]})
"""

import logging
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)


class PDFProcessorTool:
    """
    PDF extraction tool supporting text, metadata, and tables.

    Returns results in a format compatible with the RAG pipeline:
    Dict with keys: text, metadata, pages, tables, file_path, success
    """

    name = "pdf_processor"

    def __init__(
        self,
        max_pages: Optional[int] = None,
        extract_tables: bool = True,
        min_text_length: int = 10,
    ):
        """
        Initialize PDF processor.

        Args:
            max_pages: Max pages to process per file (None = all)
            extract_tables: Whether to attempt table extraction
            min_text_length: Minimum chars per page to keep
        """
        self.max_pages = max_pages
        self.extract_tables = extract_tables
        self.min_text_length = min_text_length

        self._backend = self._detect_backend()
        logger.info(f"PDFProcessorTool initialized (backend={self._backend})")

    @property
    def available(self) -> bool:
        return self._backend is not None

    # ------------------------------------------------------------------ #
    # PUBLIC INTERFACE
    # ------------------------------------------------------------------ #

    def process(self, file_path: str) -> Dict[str, Any]:
        """
        Process a single PDF file.

        Args:
            file_path: Path to the PDF file

        Returns:
            Dict with text, metadata, pages, tables, word_count, success
        """
        path = Path(file_path)

        if not path.exists():
            logger.warning(f"File not found: {file_path}")
            return self._error_result(file_path, "File not found")

        if path.suffix.lower() != ".pdf":
            logger.warning(f"Not a PDF file: {file_path}")
            return self._error_result(file_path, "Not a PDF file")

        if not self.available:
            logger.error("No PDF library available. Install pdfplumber or PyPDF2.")
            return self._error_result(file_path, "No PDF library installed")

        try:
            if self._backend == "pdfplumber":
                return self._process_pdfplumber(file_path)
            else:
                return self._process_pypdf2(file_path)
        except Exception as e:
            logger.error(f"PDF processing failed for {file_path}: {e}")
            return self._error_result(file_path, str(e))

    def process_multiple(self, file_paths: List[str]) -> List[Dict[str, Any]]:
        """Process multiple PDF files."""
        return [self.process(fp) for fp in file_paths]

    def invoke(self, input_data: Dict[str, Any]) -> Any:
        """
        LangChain-compatible invoke interface.

        Args:
            input_data: Dict with "file_path" or "file_paths"

        Returns:
            Single result dict or list of results
        """
        if "file_paths" in input_data:
            return {"results": self.process_multiple(input_data["file_paths"])}
        elif "file_path" in input_data:
            return self.process(input_data["file_path"])
        else:
            return self._error_result("", "No 'file_path' or 'file_paths' provided")

    # ------------------------------------------------------------------ #
    # BACKEND IMPLEMENTATIONS
    # ------------------------------------------------------------------ #

    def _process_pdfplumber(self, file_path: str) -> Dict[str, Any]:
        """Extract using pdfplumber (better table support)"""
        import pdfplumber

        pages_text = []
        all_tables = []
        metadata = {}

        with pdfplumber.open(file_path) as pdf:
            metadata = pdf.metadata or {}
            total_pages = len(pdf.pages)
            pages_to_process = (
                pdf.pages[: self.max_pages] if self.max_pages else pdf.pages
            )

            for i, page in enumerate(pages_to_process, 1):
                # Extract text
                text = page.extract_text() or ""
                if len(text.strip()) >= self.min_text_length:
                    pages_text.append({"page": i, "text": text.strip()})

                # Extract tables
                if self.extract_tables:
                    tables = page.extract_tables()
                    for table in tables:
                        if table:
                            all_tables.append(
                                {"page": i, "data": self._clean_table(table)}
                            )

        full_text = "\n\n".join(p["text"] for p in pages_text)
        word_count = len(full_text.split())

        logger.info(
            f"Extracted {word_count} words, {len(all_tables)} tables from {Path(file_path).name}"
        )

        return {
            "file_path": file_path,
            "file_name": Path(file_path).name,
            "text": full_text,
            "pages": pages_text,
            "tables": all_tables,
            "metadata": self._normalize_metadata(metadata),
            "total_pages": total_pages,
            "processed_pages": len(pages_text),
            "word_count": word_count,
            "timestamp": datetime.now().isoformat(),
            "success": True,
            "backend": "pdfplumber",
        }

    def _process_pypdf2(self, file_path: str) -> Dict[str, Any]:
        """Extract using PyPDF2 (fallback, no table support)"""
        import PyPDF2

        pages_text = []
        metadata = {}

        with open(file_path, "rb") as f:
            reader = PyPDF2.PdfReader(f)
            total_pages = len(reader.pages)

            raw_meta = reader.metadata
            if raw_meta:
                metadata = dict(raw_meta)

            pages_to_process = (
                reader.pages[: self.max_pages] if self.max_pages else reader.pages
            )

            for i, page in enumerate(pages_to_process, 1):
                text = page.extract_text() or ""
                if len(text.strip()) >= self.min_text_length:
                    pages_text.append({"page": i, "text": text.strip()})

        full_text = "\n\n".join(p["text"] for p in pages_text)
        word_count = len(full_text.split())

        logger.info(
            f"Extracted {word_count} words from {Path(file_path).name} (PyPDF2)"
        )

        return {
            "file_path": file_path,
            "file_name": Path(file_path).name,
            "text": full_text,
            "pages": pages_text,
            "tables": [],
            "metadata": self._normalize_metadata(metadata),
            "total_pages": total_pages,
            "processed_pages": len(pages_text),
            "word_count": word_count,
            "timestamp": datetime.now().isoformat(),
            "success": True,
            "backend": "pypdf2",
        }

    # ------------------------------------------------------------------ #
    # HELPERS
    # ------------------------------------------------------------------ #

    def _detect_backend(self) -> Optional[str]:
        """Detect which PDF library is available"""
        try:
            import pdfplumber  # noqa: F401
            return "pdfplumber"
        except ImportError:
            pass
        try:
            import PyPDF2  # noqa: F401
            return "pypdf2"
        except ImportError:
            pass
        logger.warning("No PDF library found. Install: pip install pdfplumber")
        return None

    def _clean_table(self, table: List[List]) -> List[List[str]]:
        """Clean table cells — replace None with empty string"""
        return [
            [str(cell).strip() if cell is not None else "" for cell in row]
            for row in table
        ]

    def _normalize_metadata(self, metadata: dict) -> dict:
        """Normalize PDF metadata to plain strings"""
        clean = {}
        for k, v in metadata.items():
            key = str(k).lstrip("/")
            clean[key] = str(v) if v is not None else ""
        return clean

    def _error_result(self, file_path: str, error: str) -> Dict[str, Any]:
        return {
            "file_path": file_path,
            "file_name": Path(file_path).name if file_path else "",
            "text": "",
            "pages": [],
            "tables": [],
            "metadata": {},
            "total_pages": 0,
            "processed_pages": 0,
            "word_count": 0,
            "timestamp": datetime.now().isoformat(),
            "success": False,
            "error": error,
        }


def build_pdf_processor(
    max_pages: Optional[int] = None,
    extract_tables: bool = True,
) -> PDFProcessorTool:
    """Factory function to create a PDF processor tool."""
    return PDFProcessorTool(max_pages=max_pages, extract_tables=extract_tables)
