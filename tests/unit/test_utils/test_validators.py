"""
Unit tests for src/utils/validators.py

All functions are pure (no I/O) except validate_file_path which touches the
filesystem — those cases use tmp_path.
"""

import pytest
from pathlib import Path

from src.utils.validators import (
    validate_query,
    validate_output_format,
    validate_agent_name,
    validate_uuid,
    validate_pagination,
    validate_file_path,
    validate_api_key,
    MIN_QUERY_LENGTH,
    MAX_QUERY_LENGTH,
    VALID_OUTPUT_FORMATS,
    VALID_AGENT_NAMES,
)


# ---------------------------------------------------------------------------
# validate_query
# ---------------------------------------------------------------------------

class TestValidateQuery:
    def test_valid_query(self):
        assert validate_query("What is Tesla's market share?") is True

    def test_minimum_length_exact(self):
        assert validate_query("hello") is True  # exactly MIN_QUERY_LENGTH=5

    def test_too_short_raises(self):
        with pytest.raises(ValueError, match="too short"):
            validate_query("hi")

    def test_empty_string_raises(self):
        with pytest.raises(ValueError):
            validate_query("")

    def test_whitespace_only_raises(self):
        with pytest.raises(ValueError):
            validate_query("    ")

    def test_none_raises(self):
        with pytest.raises(ValueError):
            validate_query(None)  # type: ignore

    def test_too_long_raises(self):
        long_query = "a" * (MAX_QUERY_LENGTH + 1)
        with pytest.raises(ValueError, match="too long"):
            validate_query(long_query)

    def test_max_length_exact(self):
        exact = "a" * MAX_QUERY_LENGTH
        assert validate_query(exact) is True

    def test_leading_trailing_whitespace_stripped(self):
        # "  hello  " strips to "hello" which is 5 chars — valid
        assert validate_query("  hello  ") is True

    def test_query_that_is_only_whitespace_and_short(self):
        # "   hi  " strips to "hi" (2 chars) — too short
        with pytest.raises(ValueError, match="too short"):
            validate_query("   hi  ")


# ---------------------------------------------------------------------------
# validate_output_format
# ---------------------------------------------------------------------------

class TestValidateOutputFormat:
    @pytest.mark.parametrize("fmt", list(VALID_OUTPUT_FORMATS))
    def test_valid_formats(self, fmt):
        assert validate_output_format(fmt) is True

    def test_invalid_format_raises(self):
        with pytest.raises(ValueError, match="Invalid output format"):
            validate_output_format("txt")

    def test_uppercase_invalid(self):
        with pytest.raises(ValueError):
            validate_output_format("Markdown")

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            validate_output_format("")


# ---------------------------------------------------------------------------
# validate_agent_name
# ---------------------------------------------------------------------------

class TestValidateAgentName:
    @pytest.mark.parametrize("name", list(VALID_AGENT_NAMES))
    def test_valid_names(self, name):
        assert validate_agent_name(name) is True

    def test_unknown_agent_raises(self):
        with pytest.raises(ValueError, match="Unknown agent"):
            validate_agent_name("ceo_agent")

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            validate_agent_name("")

    def test_case_sensitive(self):
        with pytest.raises(ValueError):
            validate_agent_name("Research")


# ---------------------------------------------------------------------------
# validate_uuid
# ---------------------------------------------------------------------------

class TestValidateUUID:
    VALID = "550e8400-e29b-41d4-a716-446655440000"

    def test_valid_uuid(self):
        assert validate_uuid(self.VALID) is True

    def test_uppercase_uuid(self):
        assert validate_uuid(self.VALID.upper()) is True

    def test_missing_hyphens_raises(self):
        with pytest.raises(ValueError, match="valid UUID"):
            validate_uuid("550e8400e29b41d4a716446655440000")

    def test_too_short_raises(self):
        with pytest.raises(ValueError):
            validate_uuid("550e8400-e29b")

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            validate_uuid("")

    def test_field_name_in_message(self):
        with pytest.raises(ValueError, match="session_id"):
            validate_uuid("bad", field_name="session_id")


# ---------------------------------------------------------------------------
# validate_pagination
# ---------------------------------------------------------------------------

class TestValidatePagination:
    def test_valid(self):
        assert validate_pagination(1, 20) is True

    def test_page_zero_raises(self):
        with pytest.raises(ValueError, match="page must be"):
            validate_pagination(0, 20)

    def test_page_negative_raises(self):
        with pytest.raises(ValueError):
            validate_pagination(-1, 20)

    def test_page_size_zero_raises(self):
        with pytest.raises(ValueError, match="page_size must be"):
            validate_pagination(1, 0)

    def test_page_size_exceeds_max_raises(self):
        with pytest.raises(ValueError, match="cannot exceed"):
            validate_pagination(1, 101)

    def test_custom_max(self):
        assert validate_pagination(1, 500, max_page_size=500) is True


# ---------------------------------------------------------------------------
# validate_file_path
# ---------------------------------------------------------------------------

class TestValidateFilePath:
    def test_existing_file_valid(self, tmp_path):
        f = tmp_path / "test.pdf"
        f.write_bytes(b"data")
        assert validate_file_path(str(f), must_exist=True) is True

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(ValueError, match="not found"):
            validate_file_path(str(tmp_path / "missing.pdf"), must_exist=True)

    def test_wrong_extension_raises(self, tmp_path):
        f = tmp_path / "test.exe"
        f.write_bytes(b"data")
        with pytest.raises(ValueError, match="Unsupported file type"):
            validate_file_path(str(f), must_exist=True, allowed_extensions={".pdf", ".csv"})

    def test_allowed_extension_passes(self, tmp_path):
        f = tmp_path / "data.csv"
        f.write_bytes(b"a,b\n1,2")
        assert validate_file_path(str(f), must_exist=True, allowed_extensions={".csv"}) is True

    def test_must_exist_false_skips_fs_check(self, tmp_path):
        path = str(tmp_path / "nonexistent.pdf")
        assert validate_file_path(path, must_exist=False) is True

    def test_empty_path_raises(self):
        with pytest.raises(ValueError, match="non-empty string"):
            validate_file_path("", must_exist=False)


# ---------------------------------------------------------------------------
# validate_api_key
# ---------------------------------------------------------------------------

class TestValidateApiKey:
    def test_valid_key(self):
        assert validate_api_key("sk-ant-abc123") is True

    def test_none_raises(self):
        with pytest.raises(ValueError, match="missing or empty"):
            validate_api_key(None)

    def test_empty_raises(self):
        with pytest.raises(ValueError):
            validate_api_key("")

    def test_whitespace_only_raises(self):
        with pytest.raises(ValueError):
            validate_api_key("   ")

    def test_custom_name_in_message(self):
        with pytest.raises(ValueError, match="TAVILY_API_KEY"):
            validate_api_key(None, name="TAVILY_API_KEY")
