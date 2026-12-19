from pipeline.extract import extract_all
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
