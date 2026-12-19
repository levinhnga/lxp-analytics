from tests.conftest import ROOT


def test_completion_rate_joins_enrollments_and_completions():
    sql = (ROOT / "dbt" / "models" / "kpi" / "completion_rate.sql").read_text().lower()
    assert "source('mart', 'enrollments')" in sql
    assert "source('mart', 'completions')" in sql
    assert "tenant_id" in sql
    assert "email" not in sql
