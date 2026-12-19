from tests.conftest import ROOT


def test_local_install_avoids_docker():
    script = (ROOT / "scripts" / "host" / "install_local.sh").read_text().lower()
    assert "docker-compose" not in script
    assert "docker run" not in script
    assert "postgresql@16" in script
