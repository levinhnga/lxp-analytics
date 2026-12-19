from __future__ import annotations

from pipeline.crawl import crawl
from shared.metrics import LOADS
from worker.notify import notify_refresh


def run_batch(settings) -> list[str]:
    _require_connections(settings)
    tenants = crawl(settings)
    LOADS.labels("batch").inc()
    notify_refresh(settings, tenants)
    write_tenant_insights(settings)
    return tenants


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


def _require_connections(settings) -> None:
    if not settings.lxp_sql_connection:
        raise RuntimeError("LXP_SQL_CONNECTION is not set")
    if not settings.postgres_dsn:
        raise RuntimeError("POSTGRES_DSN is not set")
