from tests.conftest import ROOT


def test_platform_sql_isolates_tenants_and_limits_metabase():
    sql = (ROOT / "sql" / "01-platform.sql").read_text()
    assert "assert_tenant_isolation" in sql
    assert "metabase_reader" in sql
    assert "CREATE SCHEMA mart" in sql
    assert "app.extract_cursor" in sql
    assert "CREATE MATERIALIZED VIEW kpi." not in sql
    assert "CREATE TABLE kpi.active_learners" in sql
    assert "metabase.clear_tenant_views()" in sql
