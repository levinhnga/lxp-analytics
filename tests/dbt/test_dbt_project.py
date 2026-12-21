from tests.conftest import ROOT


def test_dbt_project_owns_the_kpi_schema():
    project = (ROOT / "dbt" / "dbt_project.yml").read_text()
    assert "+materialized: table" in project
    assert "select metabase.clear_tenant_views()" in project
    assert "select metabase.refresh_tenant_views()" in project
    assert "simzy_data" in project
    profile = (ROOT / "dbt" / "profiles.yml").read_text()
    assert "schema: kpi" in profile
    sources = (ROOT / "dbt" / "models" / "sources.yml").read_text()
    assert "name: mart" in sources
    assert "learning_activity" in sources
