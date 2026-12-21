from __future__ import annotations

from shared.database.postgres import fetch_rows


def load_rows(dsn: str) -> list[dict]:
    return fetch_rows(
        dsn,
        """
        SELECT activity_kind, passed, runtime_ms
        FROM mart.learning_activity
        WHERE passed IS NOT NULL AND runtime_ms IS NOT NULL
        """,
    )
