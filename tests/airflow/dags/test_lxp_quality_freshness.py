from tests.conftest import ROOT


def test_quality_freshness_dag_checks_hourly():
    dag = (ROOT / "airflow" / "dags" / "lxp_quality_freshness.py").read_text()
    assert 'dag_id="lxp_quality_freshness"' in dag
    assert "0 * * * *" in dag
    assert "pipeline.gx.monitor" in dag
