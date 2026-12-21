from tests.conftest import ROOT


def test_grafana_dashboard_includes_logs():
    dashboard = (ROOT / "observability" / "grafana" / "dashboards" / "platform.json").read_text()
    assert "Analytics logs" in dashboard
    assert '"uid": "loki"' in dashboard
