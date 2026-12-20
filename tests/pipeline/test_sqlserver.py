import pytest

from pipeline.sqlserver import encode_cursor, iter_pages, page_statement, parse_sqlserver


def test_sqlserver_connection_is_parsed():
    parsed = parse_sqlserver("Server=localhost,1433;Database=LXP;User ID=reader;Password=secret")
    assert parsed["database"] == "LXP"
    assert parsed["user"] == "reader"
    assert parsed["port"] == 1433


def test_sqlserver_connection_accepts_tcp_server_prefix():
    parsed = parse_sqlserver(
        "Server=tcp:simzyserver.database.windows.net,1433;"
        "Initial Catalog=LXP;User ID=simzy;Password=secret"
    )
    assert parsed["server"] == "simzyserver.database.windows.net"
    assert parsed["port"] == 1433


def test_sqlserver_connection_requires_a_server():
    with pytest.raises(ValueError, match="server"):
        parse_sqlserver("Database=LXP;User ID=reader;Password=secret")


def test_page_statement_uses_keyset_pagination():
    sql, params = page_statement("SELECT Id AS user_id FROM AppUsers", ("user_id",), 5000, "abc")
    assert "TOP 5000" in sql
    assert "page_src.user_id > %s" in sql
    assert params == ("abc",)
    _, numeric = page_statement("SELECT Id AS attempt_id FROM Attempts", ("attempt_id",), 5000, "42")
    assert numeric == (42,)


def test_iter_pages_stops_after_a_short_page():
    connection = PagedConnection(
        [
            [{"user_id": "1"}, {"user_id": "2"}],
            [{"user_id": "3"}],
        ]
    )
    pages = list(iter_pages(connection, "SELECT Id AS user_id FROM AppUsers", ("user_id",), 2))
    assert pages == [[{"user_id": "1"}, {"user_id": "2"}], [{"user_id": "3"}]]
    assert encode_cursor(("user_id",), pages[-1][-1]) == "3"


class PagedConnection:
    def __init__(self, pages):
        self.pages = list(pages)

    def cursor(self, as_dict=False):
        return PagedCursor(self)


class PagedCursor:
    def __init__(self, connection):
        self.connection = connection

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, statement, params=()):
        self.statement = statement

    def fetchall(self):
        if not self.connection.pages:
            return []
        return self.connection.pages.pop(0)
