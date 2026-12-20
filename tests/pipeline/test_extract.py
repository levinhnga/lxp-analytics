from pipeline.extract import extract_all, extract_pages
from pipeline.extracted import Extracted


class FakeCursor:
    def __init__(self):
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, statement, params=()):
        self.statements.append(statement)

    def fetchall(self):
        return []


class FakeConnection:
    def cursor(self, as_dict=False):
        return FakeCursor()


def test_extract_all_returns_an_extracted_batch():
    extracted = extract_all(FakeConnection())
    assert isinstance(extracted, Extracted)
    assert extracted.users == []


def test_user_extraction_uses_selected_identity_table(monkeypatch):
    statements = []
    monkeypatch.setattr("pipeline.extract.iter_pages", lambda _, sql, *args: statements.append(sql) or [])
    list(extract_pages(None, "users", identity_tables="aspnet"))
    assert "FROM AspNetUsers" in statements[0]
