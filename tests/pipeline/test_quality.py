from datetime import datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from airbyte.streams import STREAMS
from pipeline import landing
from pipeline.gx import history, validation
from pipeline.gx.validation import LandingQualityError, validate_landing

TENANT = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
OTHER = "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb"
USER = "cccccccc-cccc-cccc-cccc-cccccccccccc"


def _tables():
    return {stream["name"]: [] for stream in STREAMS}


def _stream(report, name):
    return next(stream for stream in report.streams if stream.name == name)


def test_valid_keys_and_empty_streams_pass_with_analytics_disabled(monkeypatch):
    original_get_context = validation.gx.get_context

    def get_local_context(*, mode, project_config):
        assert mode == "ephemeral"
        assert project_config.analytics_enabled is False
        return original_get_context(mode=mode, project_config=project_config)

    monkeypatch.setattr(validation.gx, "get_context", get_local_context)
    tables = _tables()
    tables["AppUsers"] = [{"id": USER, "tenantid": TENANT}]
    report = validate_landing(tables)
    assert not report.critical_failures
    assert _stream(report, "AppUsers").bad_count == 0


@pytest.mark.parametrize(
    ("rows", "rule"),
    [
        ([{"id": None}], "id_not_null"),
        ([{"id": "sensitive-id"}, {"id": "sensitive-id"}], "id_unique"),
        ([{}], "id_not_null"),
    ],
)
def test_invalid_primary_keys_are_critical_without_logging_values(rows, rule, caplog):
    tables = _tables()
    tables["AppUsers"] = rows
    report = validate_landing(tables)
    assert any(f"AppUsers.{rule}" in failure for failure in report.critical_failures)
    assert "sensitive-id" not in caplog.text
    assert "sensitive-id" not in str(report.critical_failures)


def test_business_rules_detect_bad_rows_without_blocking():
    now = datetime.now(timezone.utc)
    tables = _tables()
    tables["AppUsers"] = [{"id": USER, "tenantid": TENANT}, {"id": OTHER, "tenantid": None}]
    tables["Courses"] = [{"id": 1, "tenantid": TENANT}]
    tables["UserCourses"] = [
        {"id": 10, "tenantid": TENANT, "userid": USER, "courseid": 1},
        {"id": 11, "tenantid": OTHER, "userid": USER, "courseid": 1},
        {"id": 12, "tenantid": TENANT, "userid": None, "courseid": 1},
    ]
    tables["SubscriptionPrices"] = [{"id": 1, "price": Decimal("-1")}]
    tables["UserSubscriptions"] = [{"id": 1, "tenantid": TENANT, "startdate": now, "enddate": now - timedelta(days=1)}]
    tables["UserGlobalSubmissionLogs"] = [
        {"id": 1, "tenantid": TENANT, "totalruntimems": -5, "startedat": now, "completedat": now - timedelta(days=1)}
    ]
    report = validate_landing(tables)

    assert not report.critical_failures
    enrollments = _stream(report, "UserCourses")
    assert enrollments.row_count == 3 and enrollments.bad_count == 2
    assert enrollments.rule_counts["unmatched_enrollment_user"] == 1
    assert enrollments.rule_counts["unmatched_enrollment_course"] == 1
    assert enrollments.rule_counts["missing_required_value"] == 1
    assert _stream(report, "AppUsers").rule_counts["missing_tenant"] == 1
    assert _stream(report, "SubscriptionPrices").rule_counts["negative_price"] == 1
    assert _stream(report, "UserSubscriptions").rule_counts["invalid_date_range"] == 1
    assert _stream(report, "UserGlobalSubmissionLogs").rule_counts["negative_runtime"] == 1
    assert _stream(report, "UserGlobalSubmissionLogs").rule_counts["invalid_date_range"] == 1
    assert any(sample.source_id == "11" and sample.failed_rules for sample in report.samples)
    assert any(sample.source_id == "10" and not sample.failed_rules for sample in report.samples)


def test_types_volume_baseline_and_sample_cap():
    tables = _tables()
    tables["Courses"] = [{"id": number, "tenantid": TENANT} for number in range(1200)]
    tables["SubscriptionPrices"] = [{"id": 1, "price": "not-a-number"}]
    report = validate_landing(tables, {"Courses": 600, "SubscriptionPrices": 2})

    assert _stream(report, "Courses").warnings == ("volume_change",)
    assert not _stream(report, "SubscriptionPrices").warnings
    assert _stream(report, "SubscriptionPrices").rule_counts["invalid_type"] == 1
    assert len(report.samples) == 1000
    assert any(sample.failed_rules for sample in report.samples)
    assert any(not sample.failed_rules for sample in report.samples)


@pytest.mark.parametrize(
    ("current", "previous", "warning"),
    [(1, None, False), (0, 0, False), (1, 0, True), (150, 100, False), (151, 100, True), (49, 100, True)],
)
def test_volume_threshold_uses_the_previous_successful_count(current, previous, warning):
    assert validation._volume_warning(current, previous) is warning


def test_schema_type_warnings_are_included_in_the_report():
    tables = _tables()
    report = validate_landing(tables, schema_warnings={"Tenants": ["invalid_schema_type:id:23"]})
    assert _stream(report, "Tenants").warnings == ("invalid_schema_type:id:23",)
    assert not report.critical_failures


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

    tables = _tables()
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
