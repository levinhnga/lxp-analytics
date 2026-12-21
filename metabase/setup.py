from __future__ import annotations

from metabase.dashboards import ensure_dashboards
from metabase.database import ensure_database, tenant_views
from metabase.session import open_session
from shared.http.api import ApiClient


def setup(settings) -> int:
    if not settings.metabase_admin_password or not settings.metabase_reader_password:
        return _skip("Metabase passwords are not in the secret file.")
    client = ApiClient(settings.metabase_url)
    properties = _properties(client)
    if properties is None:
        return 0
    token = None if properties.get("has-user-setup") else properties.get("setup-token")
    session = open_session(client, settings, token)
    if session is None:
        return _skip("Metabase login failed.")
    client = client.with_headers({"X-Metabase-Session": session})
    database_id = ensure_database(client, settings)
    views = tenant_views(client, database_id)
    ensure_dashboards(client, database_id, views)
    if not views:
        print("Metabase is ready. Tenant views appear after the first LXP batch.")
        return 0
    print("Metabase dashboards are ready for the tenant views.")
    return 0


def _properties(client: ApiClient) -> dict | None:
    try:
        response = client.get("/api/session/properties", timeout=5.0)
        response.raise_for_status()
        return response.json()
    except Exception as exc:
        print(f"Metabase is not running ({type(exc).__name__}). Dashboards were not created.")
        return None


def _skip(reason: str) -> int:
    print(f"{reason} Dashboards were not created.")
    return 0


def main() -> int:
    from shared.config.settings import Settings

    return setup(Settings.load())
