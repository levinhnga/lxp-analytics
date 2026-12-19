from __future__ import annotations

import logging

import httpx

logger = logging.getLogger("simzy.metabase")

DASHBOARDS = (
    {
        "name": "Users by country",
        "prefix": "learners_by_country__",
        "sql": "SELECT region, country, user_count FROM metabase.{view} ORDER BY user_count DESC",
    },
    {
        "name": "Prompt usage",
        "prefix": "prompt_usage__",
        "sql": "SELECT prompt_section_id, request_count FROM metabase.{view} ORDER BY request_count DESC",
    },
    {
        "name": "Campaign deliveries",
        "prefix": "campaign_deliveries__",
        "sql": "SELECT delivery_id, status, sent_at, opened_at, clicked_at FROM metabase.{view}",
    },
)


def card_query(database_id: int, name: str, statement: str) -> dict:
    return {
        "name": name,
        "dataset_query": {
            "type": "native",
            "native": {"query": statement},
            "database": database_id,
        },
        "display": "table",
        "visualization_settings": {},
    }


def setup(settings) -> int:
    if not settings.metabase_admin_password or not settings.metabase_reader_password:
        print("Metabase passwords are not in the secret file. Dashboards were not created.")
        return 0
    base = settings.metabase_url.rstrip("/")
    try:
        properties = httpx.get(f"{base}/api/session/properties", timeout=5.0)
        properties.raise_for_status()
    except Exception as exc:
        print(f"Metabase is not running ({type(exc).__name__}). Dashboards were not created.")
        return 0

    payload = properties.json()
    token = None if payload.get("has-user-setup") else payload.get("setup-token")
    session = _session(base, settings, token)
    if session is None:
        print("Metabase login failed. Dashboards were not created.")
        return 0
    headers = {"X-Metabase-Session": session}
    database_id = _database(base, headers, settings)
    views = _views(base, headers, database_id)
    existing = httpx.get(f"{base}/api/dashboard", headers=headers, timeout=15.0)
    existing.raise_for_status()
    existing_names = {row.get("name") for row in existing.json()}
    for spec in DASHBOARDS:
        if spec["name"] in existing_names:
            continue
        matched = [
            name
            for name in views
            if name.startswith(spec["prefix"]) and name.replace("_", "").isalnum()
        ]
        if not matched:
            continue
        dashboard = httpx.post(
            f"{base}/api/dashboard",
            headers=headers,
            json={"name": spec["name"]},
            timeout=15.0,
        )
        dashboard.raise_for_status()
        dashboard_id = dashboard.json()["id"]
        cards = []
        for index, view in enumerate(matched):
            created = httpx.post(
                f"{base}/api/card",
                headers=headers,
                json=card_query(database_id, f"{spec['name']} {view}", spec["sql"].format(view=view)),
                timeout=15.0,
            )
            created.raise_for_status()
            cards.append(
                {
                    "id": -1 - index,
                    "card_id": created.json()["id"],
                    "row": index * 8,
                    "col": 0,
                    "size_x": 12,
                    "size_y": 8,
                }
            )
        httpx.put(
            f"{base}/api/dashboard/{dashboard_id}/cards",
            headers=headers,
            json={"cards": cards},
            timeout=15.0,
        ).raise_for_status()
    if not views:
        print("Metabase is ready. Tenant views appear after the first LXP batch.")
        return 0
    print("Metabase dashboards are ready for the tenant views.")
    return 0


def _admin_email(settings) -> str:
    email = (settings.metabase_admin_email or "").strip()
    if not email or email.endswith("@localhost"):
        return "admin@simzy.local"
    return email


def _session(base: str, settings, setup_token: str | None) -> str | None:
    email = _admin_email(settings)
    if setup_token:
        response = httpx.post(
            f"{base}/api/setup",
            json={
                "token": setup_token,
                "user": {
                    "email": email,
                    "password": settings.metabase_admin_password,
                    "first_name": "Simzy",
                    "last_name": "Data",
                    "site_name": "Simzy",
                },
                "prefs": {"site_name": "Simzy", "allow_tracking": False},
            },
            timeout=30.0,
        )
        if response.status_code < 400 and response.json().get("id"):
            return response.json()["id"]
        logger.warning("Metabase setup returned %s", response.status_code)
    response = httpx.post(
        f"{base}/api/session",
        json={"username": email, "password": settings.metabase_admin_password},
        timeout=15.0,
    )
    if response.status_code >= 400:
        return None
    return response.json().get("id")


def _database(base: str, headers: dict, settings) -> int:
    existing = httpx.get(f"{base}/api/database", headers=headers, timeout=15.0)
    existing.raise_for_status()
    payload = existing.json()
    rows = payload.get("data", payload) if isinstance(payload, dict) else payload
    for row in rows:
        if row.get("name") == "Simzy marts":
            return row["id"]
    created = httpx.post(
        f"{base}/api/database",
        headers=headers,
        json={
            "engine": "postgres",
            "name": "Simzy marts",
            "details": {
                "host": settings.metabase_db_host,
                "port": 5433,
                "dbname": "simzy_data",
                "user": "metabase_reader",
                "password": settings.metabase_reader_password,
                "schema-filters-type": "inclusion",
                "schema-filters-patterns": "metabase",
            },
        },
        timeout=30.0,
    )
    created.raise_for_status()
    return created.json()["id"]


def _views(base: str, headers: dict, database_id: int) -> list[str]:
    response = httpx.get(f"{base}/api/database/{database_id}/schema/metabase", headers=headers, timeout=30.0)
    if response.status_code >= 400:
        return []
    return [row.get("name", "") for row in response.json()]


def main() -> int:
    from shared.settings import Settings

    return setup(Settings.load())
