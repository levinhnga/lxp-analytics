from __future__ import annotations

from pipeline.extract import OUTBOX_SQL, connect_lxp, fetch
from worker.outbox import outbox_jobs
from worker.queue import ValkeyQueue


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
