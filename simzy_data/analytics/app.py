from simzy_data.analytics_app import create_analytics_app, ping_postgres
from simzy_data.datasets import PostgresDatasetStore
from simzy_data.settings import Settings
from simzy_data.webhook_store import PostgresWebhookStore

settings = Settings.load()
app = create_analytics_app(
    settings,
    PostgresDatasetStore(settings.postgres_dsn),
    lambda: ping_postgres(settings.postgres_dsn),
    PostgresWebhookStore(settings.postgres_dsn),
)
