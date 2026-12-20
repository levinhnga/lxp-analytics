from __future__ import annotations

DATABASE_NAME = "Simzy marts"


def ensure_database(client, settings) -> int:
    existing = client.get("/api/database")
    existing.raise_for_status()
    for row in _rows(existing.json()):
        if row.get("name") == DATABASE_NAME:
            return row["id"]
    created = client.post("/api/database", json=_database_payload(settings), timeout=30.0)
    created.raise_for_status()
    return created.json()["id"]


def tenant_views(client, database_id: int) -> list[str]:
    response = client.get(f"/api/database/{database_id}/schema/metabase", timeout=30.0)
    if response.status_code >= 400:
        return []
    return [row.get("name", "") for row in response.json()]


def _rows(payload) -> list[dict]:
    if isinstance(payload, dict):
        return list(payload.get("data", payload))
    return list(payload)


def _database_payload(settings) -> dict:
    return {
        "engine": "postgres",
        "name": DATABASE_NAME,
        "details": {
            "host": settings.metabase_db_host,
            "port": getattr(settings, "metabase_db_port", 5433),
            "dbname": "simzy_data",
            "user": "metabase_reader",
            "password": settings.metabase_reader_password,
            "schema-filters-type": "inclusion",
            "schema-filters-patterns": "metabase",
        },
    }
