from __future__ import annotations

from datetime import datetime, timedelta, timezone

import psycopg

from shared.config.settings import Settings

MAX_SYNC_AGE = timedelta(hours=36)


def check_freshness(last_batch_at: datetime | None, now: datetime) -> None:
    if last_batch_at is None:
        raise RuntimeError("Warehouse sync has never completed successfully")
    age = now - last_batch_at
    if age < timedelta(0):
        raise RuntimeError("Last successful warehouse sync is in the future")
    if age > MAX_SYNC_AGE:
        raise RuntimeError(f"Last successful warehouse sync is stale: {age}")


def main() -> None:
    settings = Settings.load()
    if not settings.postgres_dsn:
        raise RuntimeError("POSTGRES_DSN is not set")
    with psycopg.connect(settings.postgres_dsn) as connection:
        result = connection.execute("SELECT last_batch_at FROM app.load_state WHERE id = 1").fetchone()
        if result is None:
            raise RuntimeError("Warehouse load state is missing")
        connection.execute("DELETE FROM app.data_quality_runs WHERE observed_at < now() - interval '30 days'")
    check_freshness(result[0], datetime.now(timezone.utc))


if __name__ == "__main__":
    main()
