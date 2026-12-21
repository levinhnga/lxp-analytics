from shared.database.postgres import execute, fetch_rows


def test_postgres_helpers_are_callables():
    assert callable(fetch_rows)
    assert callable(execute)
