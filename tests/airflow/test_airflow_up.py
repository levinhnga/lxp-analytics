from tests.conftest import ROOT


def test_airflow_script_stays_local_and_uses_uv():
    script = (ROOT / "scripts" / "airflow" / "airflow_up.sh").read_text().lower()
    for banned in ("docker", "openai", "langfuse.com"):
        assert banned not in script
    assert "sequentialexecutor" in script
    assert "127.0.0.1" in script
    assert 'path="$venv/bin:$path"' in script
    assert "uv venv" in script
    assert "uv pip install" in script
    assert "python3.12 -m venv" not in script
