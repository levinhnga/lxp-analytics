from tests.conftest import ROOT


def test_active_learners_stays_on_the_user_mart():
    sql = (ROOT / "dbt" / "models" / "kpi" / "active_learners.sql").read_text().lower()
    assert "tenant_id" in sql
    assert "source('mart', 'users')" in sql
    assert "email" not in sql


def test_active_learners_matches_the_existing_activity_window():
    model = (ROOT / "dbt" / "models" / "kpi" / "active_learners.sql").read_text()
    assert "last_login_at >= current_timestamp - interval '30 days'" in model
    assert "FROM {{ source('mart', 'learning_activity') }}" in model
    assert "occurred_at >= current_timestamp - interval '30 days'" in model
