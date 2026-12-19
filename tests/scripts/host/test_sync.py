from tests.conftest import ROOT


def test_dependency_install_uses_uv():
    sync = (ROOT / "scripts" / "host" / "sync.sh").read_text().lower()
    assert "uv sync" in sync
    assert "pip install" not in sync
