from tests.conftest import ROOT


def test_airbyte_install_uses_local_docker():
    script = (ROOT / "scripts" / "airbyte" / "install.sh").read_text()
    assert "abctl local install" in script
    assert "Airbyte Cloud" not in script
    assert "127.0.0.1:8000" in script
    assert "github.com/airbytehq/abctl/releases" in script
    assert "airbyte-abctl-control-plane" in script
    assert "-size 0" in script
