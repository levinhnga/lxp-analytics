from tests.conftest import ROOT


def test_attempts_count_learning_activity():
    sql = (ROOT / "dbt" / "models" / "kpi" / "attempts.sql").read_text().lower()
    assert "source('mart', 'learning_activity')" in sql
    assert "tenant_id" in sql
    assert "email" not in sql
