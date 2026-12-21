from tests.conftest import ROOT


def test_airflow_image_installs_warehouse_dependencies_in_separate_venv():
    dockerfile = (ROOT / "airflow" / "Dockerfile").read_text()
    assert "/opt/simzy-venv/bin/pip install" in dockerfile
    assert "RUN pip install" not in dockerfile
