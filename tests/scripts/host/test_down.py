from tests.conftest import ROOT


def test_docker_stop_script_stops_compose():
    script = (ROOT / "scripts" / "docker" / "down.sh").read_text()
    assert "docker compose" in script
    assert ".lxp-analytics" in script
