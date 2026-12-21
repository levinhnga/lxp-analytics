from types import SimpleNamespace

import pytest

from airbyte.streams import STREAMS
from pipeline import landing
from pipeline import quality
from pipeline.quality import LandingQualityError, validate_landing


def _tables():
    return {stream["name"]: [] for stream in STREAMS}


def test_valid_keys_and_empty_streams_pass_with_analytics_disabled(monkeypatch):
    original_get_context = quality.gx.get_context

    def get_local_context(*, mode, project_config):
        assert mode == "ephemeral"
        assert project_config.analytics_enabled is False
        return original_get_context(mode=mode, project_config=project_config)

    monkeypatch.setattr(quality.gx, "get_context", get_local_context)
    tables = _tables()
    tables["AppUsers"] = [{"id": "one"}, {"id": "two"}]
    validate_landing(tables)


@pytest.mark.parametrize(
    ("rows", "expectation"),
    [
        ([{"id": None}], "expect_column_values_to_not_be_null"),
        ([{"id": "sensitive-id"}, {"id": "sensitive-id"}], "expect_column_values_to_be_unique"),
        ([{}], "expect_column_values_to_not_be_null"),
    ],
)
def test_invalid_primary_keys_fail_without_logging_values(rows, expectation):
    tables = _tables()
    tables["AppUsers"] = rows

    with pytest.raises(LandingQualityError) as error:
        validate_landing(tables)

    assert "AppUsers" in str(error.value)
    assert expectation in str(error.value)
    assert "sensitive-id" not in str(error.value)


def test_invalid_landing_does_not_start_warehouse_load(monkeypatch):
    class Warehouse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def transaction(self):
            pytest.fail("warehouse writes must not start after a GX failure")

    tables = _tables()
    tables["Tenants"] = [{"id": None}]
    monkeypatch.setattr(landing.psycopg, "connect", lambda _dsn: Warehouse())
    monkeypatch.setattr(landing, "_read_landing", lambda *_args: tables)

    with pytest.raises(LandingQualityError):
        landing.load_from_landing(SimpleNamespace(postgres_dsn="local", lxp_identity_tables="aspnet"))
