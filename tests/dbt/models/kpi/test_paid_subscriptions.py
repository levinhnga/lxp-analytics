from tests.conftest import ROOT


def test_paid_subscriptions_stay_on_active_paid_rows():
    sql = (ROOT / "dbt" / "models" / "kpi" / "paid_subscriptions.sql").read_text().lower()
    assert "source('mart', 'subscriptions')" in sql
    assert "is_paid" in sql
    assert "email" not in sql
