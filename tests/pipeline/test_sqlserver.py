import pytest

from pipeline.sqlserver import parse_sqlserver


def test_sqlserver_connection_is_parsed():
    parsed = parse_sqlserver("Server=localhost,1433;Database=LXP;User ID=reader;Password=secret")
    assert parsed["database"] == "LXP"
    assert parsed["user"] == "reader"
    assert parsed["port"] == 1433


def test_sqlserver_connection_requires_a_server():
    with pytest.raises(ValueError, match="server"):
        parse_sqlserver("Database=LXP;User ID=reader;Password=secret")
