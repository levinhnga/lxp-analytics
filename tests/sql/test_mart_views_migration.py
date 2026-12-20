import os

import psycopg
import pytest

from tests.conftest import ROOT


@pytest.fixture
def warehouse():
    dsn = os.environ.get("TEST_MART_MIGRATION_DSN")
    if not dsn:
        pytest.skip("set TEST_MART_MIGRATION_DSN to an existing pre-migration warehouse")
    with psycopg.connect(dsn, autocommit=True) as connection:
        try:
            yield connection
        finally:
            connection.execute("ROLLBACK")


def migration():
    sql = (ROOT / "sql" / "02-mart-views.sql").read_text()
    return sql.rsplit("COMMIT;", 1)[0]


def reporting_objects(connection):
    return connection.execute(
        """
        SELECT n.nspname, c.relname, c.relkind, coalesce(c.relacl::text, ''),
               pg_get_userbyid(c.relowner)
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE (n.nspname = 'metabase' AND c.relkind = 'v')
           OR (n.nspname = 'kpi' AND c.relkind = 'm')
        ORDER BY 1, 2
        """
    ).fetchall()


def test_migration_preserves_reporting_and_reads_live_raw_data(warehouse):
    before = reporting_objects(warehouse)
    indexes = warehouse.execute(
        "SELECT indexname FROM pg_indexes WHERE schemaname = 'kpi' ORDER BY indexname"
    ).fetchall()

    warehouse.execute(migration())

    assert reporting_objects(warehouse) == before
    assert warehouse.execute(
        "SELECT indexname FROM pg_indexes WHERE schemaname = 'kpi' ORDER BY indexname"
    ).fetchall() == indexes
    assert warehouse.execute(
        "SELECT count(*) FROM pg_views WHERE schemaname = 'mart'"
    ).fetchone()[0] == 10
    assert warehouse.execute(
        "SELECT count(*) FROM pg_tables WHERE schemaname = 'mart' AND tablename = 'document_embedding'"
    ).fetchone()[0] == 1
    assert not warehouse.execute(
        "SELECT has_table_privilege('metabase_reader', 'raw.users', 'SELECT')"
    ).fetchone()[0]
    original = warehouse.execute("SELECT course_id, name FROM raw.courses LIMIT 1").fetchone()
    if original:
        warehouse.execute("UPDATE raw.courses SET name = %s WHERE course_id = %s", ("migration test", original[0]))
        assert warehouse.execute(
            "SELECT name FROM mart.courses WHERE course_id = %s", (original[0],)
        ).fetchone()[0] == "migration test"
    warehouse.execute("SELECT app.rebuild_mart()")
    warehouse.execute("SELECT app.refresh_kpis()")


def test_migration_refuses_to_discard_different_mart_rows(warehouse):
    warehouse.execute("BEGIN")
    updated = warehouse.execute(
        "UPDATE mart.courses SET name = coalesce(name, '') || ' migration test' WHERE course_id = "
        "(SELECT course_id FROM mart.courses LIMIT 1) RETURNING course_id"
    ).fetchone()
    if not updated:
        pytest.skip("warehouse has no courses to test a mismatch")

    with pytest.raises(psycopg.errors.RaiseException, match="differ; refusing to discard data"):
        warehouse.execute(migration())
