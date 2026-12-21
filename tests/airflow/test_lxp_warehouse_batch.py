from tests.conftest import ROOT


def test_daily_batch_dag_runs_the_worker():
    dag = (ROOT / "airflow" / "dags" / "lxp_warehouse_batch.py").read_text()
    assert "lxp_warehouse_batch" in dag
    assert "airbyte sync" in dag
    assert "/opt/simzy-venv/bin/python" in dag
    assert "0 2 * * *" in dag
    assert "Europe/Paris" in dag
    ignore = (ROOT / "airflow" / "dags" / ".airflowignore").read_text()
    assert r"^\._" in ignore
    assert "._*" not in ignore


def test_quality_freshness_dag_checks_hourly():
    dag = (ROOT / "airflow" / "dags" / "lxp_quality_freshness.py").read_text()
    assert 'dag_id="lxp_quality_freshness"' in dag
    assert "0 * * * *" in dag
    assert "pipeline.gx.monitor" in dag
