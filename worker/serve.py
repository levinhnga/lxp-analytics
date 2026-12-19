from __future__ import annotations

import logging

from shared.metrics import LOADS
from worker.batch import run_batch, run_incremental, write_tenant_insights
from worker.outbox_poll import poll_outbox
from worker.queue import ValkeyQueue

logger = logging.getLogger("simzy.worker")


def handle_job(settings, job: dict) -> None:
    kind = job.get("type")
    if kind == "batch":
        run_batch(settings)
    elif kind == "incremental":
        run_incremental(settings, job)
    elif kind == "write_insights":
        write_tenant_insights(settings)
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
