from tests.conftest import ROOT


def test_airbyte_stays_uninstalled_while_lxp_is_the_only_source():
    script = (ROOT / "scripts" / "airbyte" / "airbyte_community.sh").read_text()
    assert "Airbyte Community is not installed" in script
    assert "Airbyte Cloud" in script
