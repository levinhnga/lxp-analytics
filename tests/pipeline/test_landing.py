from types import SimpleNamespace

import pytest

from airbyte.streams import source_streams
from pipeline.landing import _read_landing, _source_rows


@pytest.mark.parametrize(("identity_tables", "name"), [("aspnet", "AspNetUsers"), ("app", "AppUsers")])
def test_landing_reads_selected_identity_table(identity_tables, name):
    class Cursor:
        description = [SimpleNamespace(name="Id")]

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, query):
            queries.append(query)

        def fetchall(self):
            return []

    class Connection:
        def execute(self, query):
            return [(stream["name"],) for stream in source_streams(identity_tables)]

        def cursor(self, **kwargs):
            return Cursor()

    queries = []
    tables = _read_landing(Connection(), identity_tables)
    assert "AppUsers" in tables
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

    with pytest.raises(RuntimeError, match="Tenants is missing primary key column Id"):
        _read_landing(Connection(), "aspnet")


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
