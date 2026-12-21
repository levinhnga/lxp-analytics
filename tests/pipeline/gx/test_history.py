import os
from uuid import uuid4

import psycopg
import pytest

from pipeline.gx.history import mark_succeeded, previous_counts, save_report
from pipeline.gx.validation import QualityReport, Sample, StreamResult
from tests.conftest import ROOT


def test_history_persists_samples_only_after_migration_and_expires_old_runs():
    dsn = os.environ.get("TEST_GX_DSN")
    if not dsn:
        pytest.skip("set TEST_GX_DSN to an isolated gx_quality_test database")
    with psycopg.connect(dsn) as connection:
        assert connection.execute("SELECT current_database()").fetchone()[0] == "gx_quality_test"
        if not connection.execute("SELECT 1 FROM pg_roles WHERE rolname = 'simzy_app'").fetchone():
            connection.execute("CREATE ROLE simzy_app")
        connection.execute("CREATE ROLE metabase_reader")
        connection.execute("CREATE SCHEMA app AUTHORIZATION simzy_app")
        migration = (ROOT / "sql" / "04-gx-quality.sql").read_text()
        connection.execute(migration.replace("BEGIN;", "", 1).rsplit("COMMIT;", 1)[0])

        old_id = uuid4()
        connection.execute(
            "INSERT INTO app.data_quality_runs (run_id, observed_at, completed_at, outcome) "
            "VALUES (%s, now() - interval '31 days', now() - interval '31 days', 'succeeded')",
            (old_id,),
        )
        connection.execute(
            "INSERT INTO app.data_quality_samples (run_id, stream, source_id, failed_rules) VALUES (%s, 'Users', 'expired', ARRAY[]::text[])",
            (old_id,),
        )
        report = QualityReport(
            uuid4(),
            (StreamResult("Users", 2, 1, {"missing_tenant": 1}, ("volume_change",)),),
            (Sample("Users", "bad-id", ("missing_tenant",)), Sample("Users", "good-id", ())),
            (),
        )
        save_report(connection, report)
        assert previous_counts(connection) == {}
        assert connection.execute("SELECT count(*) FROM app.data_quality_runs WHERE run_id = %s", (old_id,)).fetchone()[0] == 0
        assert connection.execute(
            "SELECT row_count, good_count, bad_count, rule_counts, warnings FROM app.data_quality_streams"
        ).fetchone() == (2, 1, 1, {"missing_tenant": 1}, ["volume_change"])
        assert connection.execute("SELECT count(*) FROM app.data_quality_samples").fetchone()[0] == 2
        assert not connection.execute(
            "SELECT has_schema_privilege('metabase_reader', 'app', 'USAGE')"
        ).fetchone()[0]
        mark_succeeded(connection, report.run_id)
        assert previous_counts(connection) == {"Users": 2}
        failed = QualityReport(uuid4(), (StreamResult("Users", 10, 1, {"id_unique": 1}, ()),), (), ("Users.id_unique: 1 invalid",))
        save_report(connection, failed)
        assert connection.execute(
            "SELECT outcome, failure_reason FROM app.data_quality_runs WHERE run_id = %s", (failed.run_id,)
        ).fetchone() == ("failed", "Users.id_unique: 1 invalid")
        assert previous_counts(connection) == {"Users": 2}
        with pytest.raises(RuntimeError, match="was not found"):
            mark_succeeded(connection, report.run_id)
        other_id = uuid4()
        connection.execute(
            "INSERT INTO app.data_quality_runs (run_id, observed_at, completed_at, outcome) "
            "VALUES (%s, now() - interval '1 hour', now() + interval '1 second', 'succeeded')",
            (other_id,),
        )
        connection.execute(
            "INSERT INTO app.data_quality_streams "
            "(run_id, stream, row_count, good_count, bad_count, rule_counts, warnings) "
            "VALUES (%s, 'Users', 8, 8, 0, '{}'::jsonb, '[]'::jsonb)",
            (other_id,),
        )
        assert previous_counts(connection) == {"Users": 8}
        connection.rollback()
