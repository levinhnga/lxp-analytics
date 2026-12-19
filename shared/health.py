from __future__ import annotations

import logging

logger = logging.getLogger("simzy.health")


def ping_postgres(dsn: str) -> bool:
    if not dsn:
        return False
    try:
        import psycopg

        with psycopg.connect(dsn, connect_timeout=2) as connection:
            connection.execute("SELECT 1")
        return True
    except Exception as exc:
        logger.warning("database check failed: %s", type(exc).__name__)
        return False
