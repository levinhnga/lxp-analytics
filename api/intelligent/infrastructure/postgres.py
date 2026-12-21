from __future__ import annotations

from shared.database.postgres import fetch_rows


def postgres_reader(dsn: str):
    def reader(statement: str, tenant_id: str, limit: int) -> list[dict]:
        return fetch_rows(dsn, statement, (tenant_id, limit))

    return reader
