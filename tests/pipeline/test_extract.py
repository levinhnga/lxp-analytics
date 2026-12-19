import pytest

from pipeline.extract import ALL_SQL, assert_extract_sql_is_safe, parse_sqlserver


def test_extract_sql_does_not_select_sensitive_columns():
    for statement in ALL_SQL:
        assert_extract_sql_is_safe(statement)
    parsed = parse_sqlserver("Server=localhost,1433;Database=LXP;User ID=reader;Password=secret")
    assert parsed["database"] == "LXP"
    assert parsed["user"] == "reader"
    assert parsed["port"] == 1433


def test_extract_sql_rejects_email_and_source_code():
    with pytest.raises(AssertionError, match="email"):
        assert_extract_sql_is_safe("SELECT email FROM AppUsers")
    with pytest.raises(AssertionError, match="sourcecode"):
        assert_extract_sql_is_safe("SELECT SourceCode FROM UserGlobalSubmissionLogs")


def test_sqlserver_connection_requires_a_server():
    with pytest.raises(ValueError, match="server"):
        parse_sqlserver("Database=LXP;User ID=reader;Password=secret")
