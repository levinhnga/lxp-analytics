from api.analytics.infrastructure.datasets import PostgresDatasetStore


def test_dataset_store_keeps_the_dsn():
    store = PostgresDatasetStore("postgresql://simzy_app:local@127.0.0.1:5433/simzy_data")
    assert store.dsn.endswith("/simzy_data")
