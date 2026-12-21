import httpx
import pytest

from airbyte.client import _validate_connection, run_sync
from airbyte.streams import source_streams

STREAMS = (
    {"name": "AspNetUsers", "columns": ["Id", "TenantId"]},
    {"name": "Courses", "columns": ["Id"]},
)


def connection():
    return {
        "configurations": {
            "streams": [
                {
                    "name": stream["name"],
                    "syncMode": "full_refresh_overwrite",
                    "selectedFields": [{"fieldPath": [column]} for column in stream["columns"]],
                }
                for stream in STREAMS
            ]
        }
    }


def test_connection_accepts_only_the_approved_columns():
    _validate_connection(connection(), STREAMS)


def test_connection_rejects_old_course_field_selection():
    streams = source_streams("aspnet")
    configured = [
        {
            "name": stream["name"],
            "syncMode": "full_refresh_overwrite",
            "selectedFields": [
                {"fieldPath": [column]}
                for column in stream["columns"]
                if not (stream["name"] == "Courses" and column == "CreatedDate")
            ],
        }
        for stream in streams
    ]
    with pytest.raises(RuntimeError, match="field selection does not match approved columns for Courses"):
        _validate_connection({"configurations": {"streams": configured}}, streams)


@pytest.mark.parametrize("change", ["extra_field", "missing_fields", "extra_stream", "wrong_sync_mode"])
def test_connection_rejects_unverified_catalog(change):
    value = connection()
    streams = value["configurations"]["streams"]
    if change == "extra_field":
        streams[0]["selectedFields"].append({"fieldPath": ["Email"]})
    elif change == "missing_fields":
        del streams[0]["selectedFields"]
    elif change == "extra_stream":
        streams.append(streams[0])
    else:
        streams[0]["syncMode"] = "full_refresh_append"
    with pytest.raises(RuntimeError, match="Airbyte"):
        _validate_connection(value, STREAMS)


def test_resume_waits_through_temporary_airbyte_failure(monkeypatch, caplog):
    class Client:
        calls = 0

        def get(self, path):
            self.calls += 1
            assert path == "/api/public/v1/jobs/42"
            if self.calls == 1:
                request = httpx.Request("GET", "http://airbyte.test/jobs/42")
                response = httpx.Response(503, request=request)
                raise httpx.HTTPStatusError("unavailable", request=request, response=response)
            return {"connectionId": "connection", "jobType": "sync", "status": "succeeded"}

    client = Client()
    monkeypatch.setattr("airbyte.client.connect", lambda _: client)
    monkeypatch.setattr("airbyte.client.time.sleep", lambda _: None)
    run_sync(None, "connection", 42)
    assert client.calls == 2
    assert "temporarily unavailable" in caplog.text


def test_resume_rejects_a_job_for_another_connection(monkeypatch):
    class Client:
        def get(self, path):
            return {"connectionId": "other", "jobType": "sync", "status": "succeeded"}

    monkeypatch.setattr("airbyte.client.connect", lambda _: Client())
    with pytest.raises(RuntimeError, match="does not belong"):
        run_sync(None, "connection", 42)


def test_incomplete_status_allows_a_retry_but_does_not_wait_forever(monkeypatch):
    class Client:
        def __init__(self, statuses):
            self.statuses = iter(statuses)

        def get(self, path):
            return {"connectionId": "connection", "jobType": "sync", "status": next(self.statuses)}

    monkeypatch.setattr("airbyte.client.time.sleep", lambda _: None)
    monkeypatch.setattr("airbyte.client.connect", lambda _: Client(["incomplete", "running", "succeeded"]))
    run_sync(None, "connection", 42)
    monkeypatch.setattr("airbyte.client.connect", lambda _: Client(["incomplete"] * 6))
    with pytest.raises(RuntimeError, match="incomplete"):
        run_sync(None, "connection", 42)
