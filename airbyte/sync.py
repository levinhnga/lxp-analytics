from __future__ import annotations

from airbyte.client import ensure_connection, run_sync
from pipeline.landing import load_from_landing
from shared.metrics import LOADS
from worker.notify import notify_refresh


def sync_warehouse(settings, resume_job_id: int | None = None) -> list[str]:
    if not settings.postgres_dsn:
        raise RuntimeError("POSTGRES_DSN is not set")
    connection_id = ensure_connection(settings)
    run_sync(settings, connection_id, resume_job_id)
    tenants = load_from_landing(settings)
    LOADS.labels("batch").inc()
    notify_refresh(settings, tenants)
    _write_insights(settings)
    return tenants


def _write_insights(settings) -> None:
    import psycopg

    from worker.insights import write_insights

    with psycopg.connect(settings.postgres_dsn) as connection:
        write_insights(
            connection,
            settings.completion_cutoff,
            settings.inactivity_days,
            settings.subscription_ending_days,
        )
