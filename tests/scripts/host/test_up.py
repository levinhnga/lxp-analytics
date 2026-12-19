from tests.conftest import ROOT


def test_host_start_script_stays_local():
    assert not (ROOT / "docker-compose.yml").exists()
    script = (ROOT / "scripts" / "host" / "up.sh").read_text().lower()
    for banned in ("openai", "azure", "metabase cloud", "grafana.net", "dbt cloud", "langfuse.com", "docker"):
        assert banned not in script
    assert "5433" in script
    assert "valkey-server" in script
    assert "loki" in script
    assert "promtail" in script
