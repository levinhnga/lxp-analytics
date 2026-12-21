from tests.conftest import ROOT


def test_dbt_migration_drops_the_old_kpis_and_refresh_function():
    sql = (ROOT / "sql" / "03-dbt-kpis.sql").read_text()
    assert "DROP MATERIALIZED VIEW IF EXISTS kpi.%I" in sql
    assert "DROP FUNCTION IF EXISTS app.refresh_kpis()" in sql
    assert "CREATE OR REPLACE FUNCTION metabase.clear_tenant_views()" in sql
    assert "CREATE TABLE kpi.active_learners" in sql
    assert "DROP VIEW metabase.%I" in sql
