from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from airbyte.streams import STREAMS, source_streams
from pipeline import landing
from pipeline.gx import history
from pipeline.gx.contracts import expected_types
from pipeline.gx.validation import LandingQualityError
from pipeline.landing import _read_landing, _source_rows
from pipeline.transform import transform_source


def test_course_creation_date_reaches_warehouse_record():
    created = datetime(2026, 12, 1)
    tenant = "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f"
    rows = _source_rows(
        "courses",
        {
            "Courses": [{
                "id": 1, "tenantid": tenant, "isactive": 1, "isdeleted": 0,
                "coursetype": 2, "createddate": created,
            }],
            "CourseTranslations": [],
        },
    )
    records = transform_source("courses", rows, datetime(2026, 12, 21, tzinfo=timezone.utc))
    assert records[0]["created_at"] == created.replace(tzinfo=timezone.utc)


def test_invalid_landing_saves_failure_before_rejecting_load(monkeypatch):
    events = []

    class Warehouse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def transaction(self):
            pytest.fail("warehouse writes must not start after a GX failure")

        def commit(self):
            events.append("committed")

    tables = {stream["name"]: [] for stream in STREAMS}
    tables["Tenants"] = [{"id": None}]
    monkeypatch.setattr(landing.psycopg, "connect", lambda _dsn: Warehouse())
    monkeypatch.setattr(landing, "_read_landing", lambda *_args: (tables, {}))
    monkeypatch.setattr(history, "previous_counts", lambda _connection: {})
    monkeypatch.setattr(history, "save_report", lambda _connection, report: events.append(report.critical_failures))

    with pytest.raises(LandingQualityError):
        landing.load_from_landing(SimpleNamespace(postgres_dsn="local", lxp_identity_tables="aspnet"))
    assert events[0] and events[1] == "committed"


def test_missing_landing_schema_saves_failure_before_rejecting_load(monkeypatch):
    events = []

    class Warehouse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def commit(self):
            events.append("committed")

    def missing_schema(*_args):
        raise landing.LandingSchemaError("Tenants", "Tenants is missing required columns: id")

    monkeypatch.setattr(landing.psycopg, "connect", lambda _dsn: Warehouse())
    monkeypatch.setattr(landing, "_read_landing", missing_schema)
    monkeypatch.setattr(history, "save_report", lambda _connection, report: events.append(report))

    with pytest.raises(landing.LandingSchemaError):
        landing.load_from_landing(SimpleNamespace(postgres_dsn="local", lxp_identity_tables="aspnet"))
    assert events[0].critical_failures == ("Tenants is missing required columns: id",)
    assert events[0].streams == ()
    assert events[1] == "committed"


@pytest.mark.parametrize(("identity_tables", "name"), [("aspnet", "AspNetUsers"), ("app", "AppUsers")])
def test_landing_reads_selected_identity_table(identity_tables, name):
    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query):
            queries.append(query)
            table = query.split('"')[1]
            stream = next(item for item in source_streams(identity_tables) if item["name"] == table)
            logical = "AppUsers" if table == name else table
            self.description = [
                SimpleNamespace(name=column, type_code=next(iter(expected_types(logical, column.lower()))))
                for column in stream["columns"]
            ]

        def fetchall(self):
            return []

    class Connection:
        def execute(self, query):
            return [(stream["name"],) for stream in source_streams(identity_tables)]

        def cursor(self, **kwargs):
            return Cursor()

    queries = []
    tables, warnings = _read_landing(Connection(), identity_tables)
    assert "AppUsers" in tables
    assert not warnings
    assert f'SELECT * FROM landing."{name}"' in queries


def test_landing_rejects_missing_primary_key_column_even_when_empty():
    class Cursor:
        description = [SimpleNamespace(name="OtherColumn")]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query):
            pass

    class Connection:
        def execute(self, query):
            return [(stream["name"],) for stream in source_streams("aspnet")]

        def cursor(self, **kwargs):
            return Cursor()

    with pytest.raises(RuntimeError, match="Tenants is missing required columns: .*id"):
        _read_landing(Connection(), "aspnet")


def test_landing_reports_schema_type_mismatch_even_when_empty():
    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query):
            table = query.split('"')[1]
            stream = next(item for item in source_streams("aspnet") if item["name"] == table)
            logical = "AppUsers" if table == "AspNetUsers" else table
            self.description = [
                SimpleNamespace(name=column, type_code=next(iter(expected_types(logical, column.lower()))))
                for column in stream["columns"]
            ]
            if table == "Tenants":
                self.description[0].type_code = 23

        def fetchall(self):
            return []

    class Connection:
        def execute(self, query):
            return [(stream["name"],) for stream in source_streams("aspnet")]

        def cursor(self, **kwargs):
            return Cursor()

    tables, warnings = _read_landing(Connection(), "aspnet")
    assert not tables["Tenants"]
    assert warnings == {"Tenants": ["invalid_schema_type:id:23"]}


def test_landing_rows_map_safe_user_columns():
    rows = _source_rows(
        "users",
        {
            "AppUsers": [
                {
                    "id": "11111111-1111-1111-1111-111111111111",
                    "tenantid": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
                    "timezone": "Europe/Paris",
                    "isactive": True,
                    "isdelete": False,
                    "isanonymous": False,
                    "createddate": None,
                    "lastlogin": None,
                }
            ]
        },
    )
    assert rows[0]["user_id"] == "11111111-1111-1111-1111-111111111111"
    assert "email" not in rows[0]


def test_prompt_counts_are_aggregated_without_prompt_text():
    rows = _source_rows(
        "prompt_counts",
        {
            "PromptLogs": [
                {
                    "id": 1,
                    "tenantid": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
                    "userid": "11111111-1111-1111-1111-111111111111",
                    "promptsectionid": 4,
                },
                {
                    "id": 2,
                    "tenantid": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
                    "userid": "11111111-1111-1111-1111-111111111111",
                    "promptsectionid": 4,
                },
            ]
        },
    )
    assert rows == [
        {
            "tenant_id": "9f8b6d2e-1c4a-4f3b-9e7d-0a1b2c3d4e5f",
            "user_id": "11111111-1111-1111-1111-111111111111",
            "prompt_section_id": 4,
            "request_count": 2,
        }
    ]
