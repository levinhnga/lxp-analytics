from __future__ import annotations

from pipeline.extract import (
    connect_lxp,
    extract_all,
    extract_course_completed,
    extract_global_judge,
    extract_project_judge,
)
from pipeline.extracted import Extracted
from pipeline.land import land_and_load
from pipeline.load import load_frames
from shared.metrics import LOADS
from worker.notify import notify_refresh
from worker.outbox import parse_course_completed, parse_judge
from worker.queue import ValkeyQueue


def run_batch(settings) -> dict[str, list[dict]]:
    _require_connections(settings, need_postgres=True)
    extracted = _extract(settings, extract_all)
    frames = land_and_load(extracted, settings.parquet_dir, lambda rows, full: load_warehouse(settings, rows, full), True)
    LOADS.labels("batch").inc()
    notify_refresh(settings, sorted({row["tenant_id"] for row in frames.get("tenants", [])}))
    enqueue(settings, {"type": "write_insights"})
    from worker.outbox_poll import poll_outbox

    poll_outbox(settings)
    return frames


def run_incremental(settings, job: dict) -> None:
    _require_connections(settings, need_postgres=False)
    extracted = _extract(settings, lambda connection: extract_job(connection, job))
    land_and_load(extracted, settings.parquet_dir, lambda rows, full: load_warehouse(settings, rows, full), False)
    LOADS.labels("incremental").inc()


def load_warehouse(settings, frames, full: bool) -> None:
    import psycopg

    with psycopg.connect(settings.postgres_dsn) as connection:
        load_frames(connection, frames, full)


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


def enqueue(settings, job: dict) -> None:
    import logging

    try:
        ValkeyQueue(settings.valkey_url).enqueue(job)
    except Exception as exc:
        logging.getLogger("simzy.worker").warning("queue unavailable: %s", type(exc).__name__)


def extract_job(connection, job: dict):
    if job.get("event_type") == "course_completed":
        user_id, course_id = parse_course_completed(job["aggregate_id"])
        return extract_course_completed(connection, user_id, course_id)
    if job.get("aggregate_type") == "UserGlobalSubmissionLog":
        user_id, linked = parse_judge(job["aggregate_id"])
        return extract_global_judge(connection, user_id, linked)
    if job.get("aggregate_type") == "UserProjectSubmissionLog":
        user_id, project_id = parse_judge(job["aggregate_id"])
        if project_id is None:
            return Extracted()
        return extract_project_judge(connection, user_id, project_id)
    return Extracted()


def _extract(settings, reader):
    connection = connect_lxp(settings.lxp_sql_connection)
    try:
        return reader(connection)
    finally:
        connection.close()


def _require_connections(settings, need_postgres: bool) -> None:
    if not settings.lxp_sql_connection:
        raise RuntimeError("LXP_SQL_CONNECTION is not set")
    if need_postgres and not settings.postgres_dsn:
        raise RuntimeError("POSTGRES_DSN is not set")
