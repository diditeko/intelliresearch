"""
CSV/Excel Processor Tool - Load and summarize tabular data

Supports CSV, TSV, and Excel (.xlsx/.xls) files using pandas.
Provides data summaries, statistics, and structured output
compatible with the Analyst Agent.

Usage:
    processor = CSVProcessorTool()
    result = processor.process("data/revenue.csv")
    result = processor.invoke({"file_path": "data/sales.xlsx"})
"""

import logging
from typing import Dict, List, Any, Optional
from pathlib import Path
from datetime import datetime

logger = logging.getLogger(__name__)

SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xls"}


class CSVProcessorTool:
    """
    Tabular data processor for CSV and Excel files.

    Returns structured data with:
    - Raw records (list of dicts)
    - Column info and dtypes
    - Descriptive statistics for numeric columns
    - Missing value report
    """

    name = "csv_processor"

    def __init__(
        self,
        max_rows: Optional[int] = None,
        include_stats: bool = True,
        encoding: str = "utf-8",
    ):
        """
        Initialize CSV/Excel processor.

        Args:
            max_rows: Max rows to load (None = all)
            include_stats: Generate descriptive statistics
            encoding: File encoding for CSV files
        """
        self.max_rows = max_rows
        self.include_stats = include_stats
        self.encoding = encoding

        logger.info(f"CSVProcessorTool initialized (max_rows={max_rows})")

    @property
    def available(self) -> bool:
        try:
            import pandas  # noqa: F401
            return True
        except ImportError:
            return False

    # ------------------------------------------------------------------ #
    # PUBLIC INTERFACE
    # ------------------------------------------------------------------ #

    def process(self, file_path: str) -> Dict[str, Any]:
        """
        Load and summarize a CSV or Excel file.

        Args:
            file_path: Path to the data file

        Returns:
            Dict with records, columns, stats, shape, success
        """
        path = Path(file_path)

        if not path.exists():
            return self._error_result(file_path, "File not found")

        if path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            return self._error_result(
                file_path,
                f"Unsupported file type '{path.suffix}'. Supported: {SUPPORTED_EXTENSIONS}",
            )

        if not self.available:
            return self._error_result(file_path, "pandas not installed. Run: pip install pandas openpyxl")

        try:
            import pandas as pd

            df = self._load_file(path, pd)

            if df is None:
                return self._error_result(file_path, "Failed to load file")

            # Trim to max_rows
            total_rows = len(df)
            if self.max_rows and total_rows > self.max_rows:
                df = df.head(self.max_rows)
                logger.info(f"Trimmed to {self.max_rows} rows (total: {total_rows})")

            result = self._build_result(df, file_path, total_rows)
            logger.info(
                f"Loaded {result['shape']['rows']} rows x {result['shape']['cols']} cols "
                f"from {path.name}"
            )
            return result

        except Exception as e:
            logger.error(f"CSV processing failed for {file_path}: {e}")
            return self._error_result(file_path, str(e))

    def process_multiple(self, file_paths: List[str]) -> List[Dict[str, Any]]:
        """Process multiple data files."""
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
    # INTERNAL HELPERS
    # ------------------------------------------------------------------ #

    def _load_file(self, path: Path, pd) -> Any:
        """Load file into a DataFrame based on extension"""
        ext = path.suffix.lower()
        try:
            if ext == ".csv":
                return pd.read_csv(path, encoding=self.encoding)
            elif ext == ".tsv":
                return pd.read_csv(path, sep="\t", encoding=self.encoding)
            elif ext in {".xlsx", ".xls"}:
                return pd.read_excel(path)
        except UnicodeDecodeError:
            # Retry with latin-1 for CSV
            if ext in {".csv", ".tsv"}:
                sep = "\t" if ext == ".tsv" else ","
                return pd.read_csv(path, sep=sep, encoding="latin-1")
        return None

    def _build_result(self, df, file_path: str, total_rows: int) -> Dict[str, Any]:
        """Build result dict from a DataFrame"""
        import pandas as pd

        # Column info
        columns = []
        for col in df.columns:
            columns.append({
                "name": col,
                "dtype": str(df[col].dtype),
                "non_null": int(df[col].notna().sum()),
                "null_count": int(df[col].isna().sum()),
                "unique": int(df[col].nunique()),
            })

        # Numeric stats
        stats = {}
        if self.include_stats:
            numeric_df = df.select_dtypes(include="number")
            if not numeric_df.empty:
                desc = numeric_df.describe().to_dict()
                # Convert numpy types to Python native
                for col, col_stats in desc.items():
                    stats[col] = {k: float(v) for k, v in col_stats.items()}

        # Records (safe serialization)
        records = []
        for _, row in df.iterrows():
            record = {}
            for col in df.columns:
                val = row[col]
                if pd.isna(val):
                    record[col] = None
                elif hasattr(val, "item"):
                    record[col] = val.item()
                else:
                    record[col] = val
            records.append(record)

        return {
            "file_path": file_path,
            "file_name": Path(file_path).name,
            "shape": {"rows": len(df), "cols": len(df.columns)},
            "total_rows_in_file": total_rows,
            "columns": columns,
            "column_names": list(df.columns),
            "numeric_columns": list(df.select_dtypes(include="number").columns),
            "stats": stats,
            "records": records,
            "timestamp": datetime.now().isoformat(),
            "success": True,
        }

    def _error_result(self, file_path: str, error: str) -> Dict[str, Any]:
        return {
            "file_path": file_path,
            "file_name": Path(file_path).name if file_path else "",
            "shape": {"rows": 0, "cols": 0},
            "total_rows_in_file": 0,
            "columns": [],
            "column_names": [],
            "numeric_columns": [],
            "stats": {},
            "records": [],
            "timestamp": datetime.now().isoformat(),
            "success": False,
            "error": error,
        }


def build_csv_processor(
    max_rows: Optional[int] = None,
    include_stats: bool = True,
) -> CSVProcessorTool:
    """Factory function to create a CSV/Excel processor tool."""
    return CSVProcessorTool(max_rows=max_rows, include_stats=include_stats)
