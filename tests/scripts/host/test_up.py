from tests.conftest import ROOT


def test_docker_start_script_runs_the_local_stack():
    assert (ROOT / "docker-compose.yml").exists()
    script = (ROOT / "scripts" / "docker" / "up.sh").read_text().lower()
    for banned in ("openai", "metabase cloud", "grafana.net", "dbt cloud", "langfuse.com", "airbyte cloud"):
        assert banned not in script
    assert "docker compose" in script
    assert "5433" in (ROOT / "docker-compose.yml").read_text()
    assert "airbyte" in script
    assert "metabase_db_host=postgres" in script
    assert "airbyte_writer" in script
    assert "grant connect, create, temp on database simzy_data to airbyte_writer" in script
    init = (ROOT / "scripts" / "docker" / "postgres-init.sh").read_text().lower()
    assert "grant connect, create, temp on database simzy_data to airbyte_writer" in init
    assert "com.docker" in script
    dockerfile = (ROOT / "airflow" / "Dockerfile").read_text()
    assert "/opt/simzy-venv/bin/pip install" in dockerfile
    assert "RUN pip install" not in dockerfile
