from tests.conftest import ROOT


def test_bootstrap_writes_the_local_secret_file():
    bootstrap = (ROOT / "scripts" / "host" / "bootstrap_host.sh").read_text()
    assert "METABASE_ADMIN_EMAIL=admin@simzy.local" in bootstrap
    assert ".lxp-analytics" in bootstrap
    assert ".simzy-data" not in bootstrap
    assert "chmod 600" in bootstrap or "umask 077" in bootstrap
