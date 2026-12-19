from tests.conftest import ROOT


def test_dbt_project_writes_local_kpi_schema():
    project = (ROOT / "dbt" / "dbt_project.yml").read_text()
    assert "dbt_kpi" in project
    assert "simzy_data" in project
    sources = (ROOT / "dbt" / "models" / "sources.yml").read_text()
    assert "name: mart" in sources
    assert "learning_activity" in sources
