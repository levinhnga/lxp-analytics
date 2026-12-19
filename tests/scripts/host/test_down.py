from tests.conftest import ROOT


def test_host_stop_script_uses_the_local_data_directory():
    script = (ROOT / "scripts" / "host" / "down.sh").read_text()
    assert ".lxp-analytics" in script
    assert "airflow-scheduler.pid" in script
    assert "docker" not in script.lower()
