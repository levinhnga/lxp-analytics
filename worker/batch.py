from __future__ import annotations

from pipeline.extract import connect_lxp, extract_all
from pipeline.land import land_and_load
from pipeline.load import load_frames
from shared.metrics import LOADS
from worker.notify import notify_refresh


def run_batch(settings) -> dict[str, list[dict]]:
    _require_connections(settings)
    extracted = _extract(settings)
    frames = land_and_load(extracted, settings.parquet_dir, lambda rows: load_warehouse(settings, rows))
    LOADS.labels("batch").inc()
    notify_refresh(settings, sorted({row["tenant_id"] for row in frames.get("tenants", [])}))
    write_tenant_insights(settings)
    return frames


def load_warehouse(settings, frames) -> None:
    import psycopg

    with psycopg.connect(settings.postgres_dsn) as connection:
        load_frames(connection, frames)


def write_tenant_insights(settings) -> None:
    import psycopg

    from worker.insights import write_insights

    with psycopg.connect(settings.postgres_dsn) as connection:
        write_insights(
            connection,
            settings.completion_cutoff,
            settings.inactivity_days,
            settings.subscription_ending_days,
        )


def _extract(settings):
    connection = connect_lxp(settings.lxp_sql_connection)
    try:
        return extract_all(connection)
    finally:
        connection.close()


def _require_connections(settings) -> None:
    if not settings.lxp_sql_connection:
        raise RuntimeError("LXP_SQL_CONNECTION is not set")
    if not settings.postgres_dsn:
        raise RuntimeError("POSTGRES_DSN is not set")
