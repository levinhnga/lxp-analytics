import pytest

from pipeline.queries import ALL_SQL, assert_extract_sql_is_safe


def test_extract_sql_does_not_select_sensitive_columns():
    for statement in ALL_SQL:
        assert_extract_sql_is_safe(statement)


def test_extract_sql_rejects_email_and_source_code():
    with pytest.raises(AssertionError, match="email"):
        assert_extract_sql_is_safe("SELECT email FROM AppUsers")
    with pytest.raises(AssertionError, match="sourcecode"):
        assert_extract_sql_is_safe("SELECT SourceCode FROM UserGlobalSubmissionLogs")
