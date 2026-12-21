from shared.database.health import ping_postgres


def test_empty_dsn_is_not_healthy():
    assert ping_postgres("") is False
