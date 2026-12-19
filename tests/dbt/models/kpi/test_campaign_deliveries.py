from tests.conftest import ROOT


def test_campaign_deliveries_count_sent_rows():
    sql = (ROOT / "dbt" / "models" / "kpi" / "campaign_deliveries.sql").read_text().lower()
    assert "source('mart', 'marketing_delivery')" in sql
    assert "sent_at" in sql
    assert "email" not in sql
