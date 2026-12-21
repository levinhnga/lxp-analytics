from __future__ import annotations

import logging
import subprocess
import time

import httpx

from airbyte.streams import assert_streams_are_safe, source_streams
from shared.database.sqlserver import parse_sqlserver

logger = logging.getLogger("simzy.airbyte")


class AirbyteClient:
    def __init__(self, base_url: str, token: str):
        self.base_url = base_url.rstrip("/")
        self.http = httpx.Client(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {token}"},
            timeout=60.0,
        )

    def get(self, path: str, **kwargs):
        response = self.http.get(path, **kwargs)
        response.raise_for_status()
        return response.json()

    def post(self, path: str, payload: dict):
        response = self.http.post(path, json=payload)
        response.raise_for_status()
        return response.json()


def local_credentials() -> dict[str, str]:
    client_id = __import__("os").environ.get("AIRBYTE_CLIENT_ID", "")
    client_secret = __import__("os").environ.get("AIRBYTE_CLIENT_SECRET", "")
    if client_id and client_secret:
        return {"client-id": client_id, "client-secret": client_secret}
    output = subprocess.check_output(["abctl", "local", "credentials"], text=True)
    values: dict[str, str] = {}
    for line in output.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip().lower().replace(" ", "-")] = value.strip()
    needed = ("client-id", "client-secret")
    if any(not values.get(key) for key in needed):
        raise RuntimeError("Airbyte local credentials are not available")
    return values


def access_token(base_url: str, credentials: dict[str, str]) -> str:
    response = httpx.post(
        f"{base_url.rstrip('/')}/api/public/v1/applications/token",
        json={
            "client_id": credentials["client-id"],
            "client_secret": credentials["client-secret"],
        },
        timeout=30.0,
    )
    if response.status_code >= 400:
        response = httpx.post(
            f"{base_url.rstrip('/')}/api/v1/applications/token",
            json={
                "client_id": credentials["client-id"],
                "client_secret": credentials["client-secret"],
            },
            timeout=30.0,
        )
    response.raise_for_status()
    payload = response.json()
    token = payload.get("access_token") or payload.get("accessToken")
    if not token:
        raise RuntimeError("Airbyte did not return an access token")
    return token


def connect(settings) -> AirbyteClient:
    return AirbyteClient(settings.airbyte_url, access_token(settings.airbyte_url, local_credentials()))


def ensure_connection(settings) -> str:
    streams = source_streams(settings.lxp_identity_tables)
    assert_streams_are_safe(streams)
    if not settings.lxp_sql_connection:
        raise RuntimeError("LXP_SQL_CONNECTION is not set")
    client = connect(settings)
    workspace_id = _workspace_id(client)
    source_id = _ensure_source(client, workspace_id, settings)
    destination_id = _ensure_destination(client, workspace_id, settings)
    connection_id = _ensure_connection(client, source_id, destination_id, streams)
    _validate_connection(client.get(f"/api/public/v1/connections/{connection_id}"), streams)
    return connection_id


def run_sync(settings, connection_id: str, job_id: int | None = None) -> None:
    client = connect(settings)
    resumed = job_id is not None
    if job_id is None:
        job = client.post("/api/public/v1/jobs", {"connectionId": connection_id, "jobType": "sync"})
        job_id = job.get("jobId") or job.get("id")
        if job_id is None:
            raise RuntimeError("Airbyte did not start a sync job")
    incomplete_polls = 0
    for _ in range(180):
        try:
            current = client.get(f"/api/public/v1/jobs/{job_id}")
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in {502, 503, 504}:
                raise
            logger.warning("Airbyte job status temporarily unavailable (HTTP %s)", exc.response.status_code)
            time.sleep(10)
            continue
        except httpx.TransportError as exc:
            logger.warning("Airbyte job status temporarily unavailable (%s)", type(exc).__name__)
            time.sleep(10)
            continue
        if resumed and (current.get("connectionId") != connection_id or current.get("jobType") != "sync"):
            raise RuntimeError("Airbyte job does not belong to the configured connection")
        status = str(current.get("status", "")).lower()
        if status in {"succeeded", "success", "completed"}:
            return
        if status in {"failed", "cancelled", "canceled"}:
            raise RuntimeError(f"Airbyte sync {status}")
        if status == "incomplete":
            incomplete_polls += 1
            if incomplete_polls >= 6:
                raise RuntimeError("Airbyte sync incomplete")
            logger.warning("Airbyte reported an incomplete sync; waiting for possible retry")
        else:
            incomplete_polls = 0
        time.sleep(10)
    raise RuntimeError("Airbyte sync timed out")


def _workspace_id(client: AirbyteClient) -> str:
    payload = client.get("/api/public/v1/workspaces")
    rows = payload.get("data") or payload.get("workspaces") or []
    if not rows:
        raise RuntimeError("Airbyte has no workspace")
    return rows[0].get("workspaceId") or rows[0]["id"]


def _ensure_source(client: AirbyteClient, workspace_id: str, settings) -> str:
    existing = _find_named(client, "/api/public/v1/sources", workspace_id, "LXP SQL Server")
    if existing:
        return existing
    parsed = parse_sqlserver(settings.lxp_sql_connection)
    created = client.post(
        "/api/public/v1/sources",
        {
            "name": "LXP SQL Server",
            "workspaceId": workspace_id,
            "configuration": {
                "sourceType": "mssql",
                "host": parsed["server"],
                "port": parsed["port"],
                "database": parsed["database"],
                "username": parsed["user"],
                "password": parsed["password"],
                "ssl_method": {"ssl_method": "encrypted_trust_server_certificate"},
                "replication_method": {"method": "STANDARD"},
            },
        },
    )
    return created.get("sourceId") or created["id"]


def _ensure_destination(client: AirbyteClient, workspace_id: str, settings) -> str:
    existing = _find_named(client, "/api/public/v1/destinations", workspace_id, "Simzy landing")
    if existing:
        return existing
    password = _secret(settings, "AIRBYTE_DB_PASSWORD")
    if not password:
        raise RuntimeError("AIRBYTE_DB_PASSWORD is not set")
    created = client.post(
        "/api/public/v1/destinations",
        {
            "name": "Simzy landing",
            "workspaceId": workspace_id,
            "configuration": {
                "destinationType": "postgres",
                "host": "host.docker.internal",
                "port": 5433,
                "database": "simzy_data",
                "username": "airbyte_writer",
                "password": password,
                "schema": "landing",
                "ssl_mode": {"mode": "disable"},
            },
        },
    )
    return created.get("destinationId") or created["id"]


def _ensure_connection(client: AirbyteClient, source_id: str, destination_id: str, streams: tuple[dict, ...]) -> str:
    payload = client.get("/api/public/v1/connections")
    for row in payload.get("data") or []:
        if row.get("sourceId") == source_id and row.get("destinationId") == destination_id:
            return row.get("connectionId") or row["id"]
    created = client.post(
        "/api/public/v1/connections",
        {
            "name": "LXP to Simzy landing",
            "sourceId": source_id,
            "destinationId": destination_id,
            "schedule": {"scheduleType": "manual"},
            "namespaceDefinition": "destination",
            "configurations": {
                "streams": [
                    {
                        "name": stream["name"],
                        "syncMode": "full_refresh_overwrite",
                        "primaryKey": [[key] for key in stream["primary_key"]],
                        "selectedFields": [{"fieldPath": [column]} for column in stream["columns"]],
                    }
                    for stream in streams
                ]
            },
        },
    )
    return created.get("connectionId") or created["id"]


def _validate_connection(connection: dict, streams: tuple[dict, ...]) -> None:
    expected = {stream["name"]: set(stream["columns"]) for stream in streams}
    configured = (connection.get("configurations") or {}).get("streams")
    if not isinstance(configured, list) or len(configured) != len(expected):
        raise RuntimeError("Airbyte connection does not contain exactly the approved streams")
    seen = set()
    for stream in configured:
        name = stream.get("name")
        fields = stream.get("selectedFields")
        if name not in expected or name in seen or stream.get("syncMode") != "full_refresh_overwrite":
            raise RuntimeError("Airbyte connection has unexpected streams or sync modes")
        if not isinstance(fields, list) or any(
            not isinstance(field, dict) or not isinstance(field.get("fieldPath"), list) or len(field["fieldPath"]) != 1
            for field in fields
        ):
            raise RuntimeError(f"Airbyte field selection is not explicit for {name}")
        selected = [field["fieldPath"][0] for field in fields]
        if len(selected) != len(expected[name]) or set(selected) != expected[name]:
            raise RuntimeError(f"Airbyte field selection does not match approved columns for {name}")
        seen.add(name)


def _find_named(client: AirbyteClient, path: str, workspace_id: str, name: str) -> str | None:
    payload = client.get(path, params={"workspaceIds": workspace_id})
    for row in payload.get("data") or []:
        if row.get("name") == name:
            return row.get("sourceId") or row.get("destinationId") or row.get("id")
    return None


def _secret(settings, key: str) -> str:
    from shared.config.env import parse_env_file

    if settings.secrets_file.is_file():
        return parse_env_file(settings.secrets_file.read_text()).get(key, "")
    return ""
