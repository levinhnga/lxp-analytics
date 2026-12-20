from api.intelligent.infrastructure.postgres import postgres_reader


def test_postgres_reader_returns_a_callable():
    reader = postgres_reader("postgresql://simzy_app:local@127.0.0.1:5433/simzy_data")
    assert callable(reader)
