"""
src/utils — Shared utility functions

Organized by concern:
  logger         — logging setup
  validators     — input validation
  parsers        — LLM output parsing
  file_handler   — file I/O
  text_processor — text cleaning / truncation / token estimation
  date_utils     — datetime helpers
"""

from src.utils.logger import setup_logging, get_logger
from src.utils.validators import (
    validate_query,
    validate_output_format,
    validate_agent_name,
    validate_file_path,
    validate_upload_file,
    validate_api_key,
    validate_uuid,
    validate_pagination,
)
from src.utils.parsers import (
    extract_json,
    parse_numbered_list,
    parse_bullet_list,
    parse_any_list,
    parse_key_value_block,
    extract_float,
    normalize_score,
    strip_markdown,
    extract_section,
)
from src.utils.file_handler import (
    ensure_dir,
    save_report,
    read_file,
    delete_file,
    list_report_files,
    save_uploaded_file,
    get_file_checksum,
)
from src.utils.text_processor import (
    truncate,
    truncate_list,
    clean_whitespace,
    clean_text,
    estimate_tokens,
    fits_in_context,
    join_items,
    build_context_block,
    relevance_score,
)
from src.utils.date_utils import (
    now_utc,
    format_dt,
    format_iso,
    elapsed_seconds,
    elapsed_human,
    from_iso,
    seconds_to_human,
)

__all__ = [
    # logger
    "setup_logging", "get_logger",
    # validators
    "validate_query", "validate_output_format", "validate_agent_name",
    "validate_file_path", "validate_upload_file", "validate_api_key",
    "validate_uuid", "validate_pagination",
    # parsers
    "extract_json", "parse_numbered_list", "parse_bullet_list", "parse_any_list",
    "parse_key_value_block", "extract_float", "normalize_score",
    "strip_markdown", "extract_section",
    # file_handler
    "ensure_dir", "save_report", "read_file", "delete_file",
    "list_report_files", "save_uploaded_file", "get_file_checksum",
    # text_processor
    "truncate", "truncate_list", "clean_whitespace", "clean_text",
    "estimate_tokens", "fits_in_context", "join_items",
    "build_context_block", "relevance_score",
    # date_utils
    "now_utc", "format_dt", "format_iso", "elapsed_seconds",
    "elapsed_human", "from_iso", "seconds_to_human",
]
