from tests.conftest import ROOT


def test_postgres_init_grants_airbyte_writer_access():
    init = (ROOT / "scripts" / "docker" / "postgres-init.sh").read_text().lower()
    assert "grant connect, create, temp on database simzy_data to airbyte_writer" in init
