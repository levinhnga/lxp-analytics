from __future__ import annotations

import logging

from pipeline.extract import (
    OUTBOX_SQL,
    connect_lxp,
    extract_all,
    extract_course_completed,
    extract_global_judge,
    extract_project_judge,
    fetch,
)
from worker.insights import write_insights
from pipeline.load import load_frames
from shared.metrics import LOADS
from worker.outbox import outbox_jobs, parse_course_completed, parse_judge
from pipeline.land import land_and_load
from worker.queue import ValkeyQueue

logger = logging.getLogger("simzy.worker")


def run_batch(settings) -> dict[str, list[dict]]:
    if not settings.lxp_sql_connection:
        raise RuntimeError("LXP_SQL_CONNECTION is not set")
    if not settings.postgres_dsn:
        raise RuntimeError("POSTGRES_DSN is not set")
    lxp = connect_lxp(settings.lxp_sql_connection)
    try:
        extracted = extract_all(lxp)
    finally:
        lxp.close()
    frames = land_and_load(extracted, settings.parquet_dir, lambda rows, full: _load(settings, rows, full), True)
    LOADS.labels("batch").inc()
    _notify(settings, sorted({row["tenant_id"] for row in frames.get("tenants", [])}))
    _enqueue(settings, {"type": "write_insights"})
    poll_outbox(settings)
    return frames


def run_incremental(settings, job: dict) -> None:
    if not settings.lxp_sql_connection:
        raise RuntimeError("LXP_SQL_CONNECTION is not set")
    lxp = connect_lxp(settings.lxp_sql_connection)
    try:
        extracted = _extract_job(lxp, job)
    finally:
        lxp.close()
    land_and_load(extracted, settings.parquet_dir, lambda rows, full: _load(settings, rows, full), False)
    LOADS.labels("incremental").inc()


def poll_outbox(settings) -> int:
    if not settings.lxp_sql_connection or not settings.postgres_dsn:
        return 0
    import psycopg

    lxp = connect_lxp(settings.lxp_sql_connection)
    try:
        with psycopg.connect(settings.postgres_dsn) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT batch_ready, outbox_cursor FROM app.load_state WHERE id = 1")
                batch_ready, cursor_id = cursor.fetchone()
            rows = fetch(lxp, OUTBOX_SQL, (cursor_id,))
            jobs = outbox_jobs(rows, bool(batch_ready))
            if not jobs:
                return 0
            queue = ValkeyQueue(settings.valkey_url)
            last = int(cursor_id)
            for job in jobs:
                queue.enqueue(job, dedupe_key=f"outbox:{job['outbox_id']}")
                last = max(last, int(job["outbox_id"]))
            with connection.cursor() as cursor:
                cursor.execute("UPDATE app.load_state SET outbox_cursor = %s WHERE id = 1", (last,))
            return len(jobs)
    finally:
        lxp.close()


def handle_job(settings, job: dict) -> None:
    kind = job.get("type")
    if kind == "batch":
        run_batch(settings)
    elif kind == "incremental":
        run_incremental(settings, job)
    elif kind == "write_insights":
        _write_insights(settings)
    else:
        logger.warning("skipped unknown job type")


def serve(settings) -> None:
    from prometheus_client import start_http_server

    start_http_server(8093, addr="127.0.0.1")
    queue = ValkeyQueue(settings.valkey_url)
    while True:
        try:
            job = queue.pop(timeout=5)
        except Exception as exc:
            logger.warning("queue pop failed: %s", type(exc).__name__)
            job = None
        if job is None:
            try:
                poll_outbox(settings)
            except Exception as exc:
                logger.warning("outbox poll failed: %s", type(exc).__name__)
            continue
        try:
            handle_job(settings, job)
        except Exception as exc:
            logger.warning("job failed: %s", type(exc).__name__)
            LOADS.labels("error").inc()


def _extract_job(connection, job: dict):
    from pipeline.transform import Extracted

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


def _load(settings, frames, full: bool) -> None:
    import psycopg

    with psycopg.connect(settings.postgres_dsn) as connection:
        load_frames(connection, frames, full)


def _write_insights(settings) -> None:
    import psycopg

    with psycopg.connect(settings.postgres_dsn) as connection:
        write_insights(
            connection,
            settings.completion_cutoff,
            settings.inactivity_days,
            settings.subscription_ending_days,
        )


def _enqueue(settings, job: dict) -> None:
    try:
        ValkeyQueue(settings.valkey_url).enqueue(job)
    except Exception as exc:
        logger.warning("queue unavailable: %s", type(exc).__name__)


def _notify(settings, tenants: list[str]) -> None:
    if not settings.internal_token or not tenants:
        return
    try:
        import httpx

        httpx.post(
            "http://127.0.0.1:8091/internal/webhooks/fanout",
            json={"event": "dataset.refreshed", "dataset": "all", "tenants": tenants},
            headers={"X-Internal-Token": settings.internal_token},
            timeout=5.0,
        )
    except Exception as exc:
        logger.warning("webhook fanout skipped: %s", type(exc).__name__)
