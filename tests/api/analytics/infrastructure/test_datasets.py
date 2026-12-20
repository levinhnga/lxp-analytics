from api.analytics.infrastructure.datasets import PostgresDatasetStore, _sqlalchemy_url


def test_dataset_store_keeps_the_dsn():
    store = PostgresDatasetStore("postgresql://simzy_app:local@127.0.0.1:5433/simzy_data")
    assert store.dsn.endswith("/simzy_data")
    assert store.engine.url.drivername == "postgresql+psycopg"


def test_sqlalchemy_url_uses_the_psycopg_driver():
    assert _sqlalchemy_url("postgresql://simzy_app:local@127.0.0.1:5433/simzy_data").startswith(
        "postgresql+psycopg://"
    )
