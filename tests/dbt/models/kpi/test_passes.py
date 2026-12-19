from tests.conftest import ROOT


def test_passes_count_passed_activity():
    sql = (ROOT / "dbt" / "models" / "kpi" / "passes.sql").read_text().lower()
    assert "source('mart', 'learning_activity')" in sql
    assert "where passed" in sql
    assert "email" not in sql
