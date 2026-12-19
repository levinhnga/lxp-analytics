from tests.conftest import ROOT


def test_sql_init_applies_the_platform_schema():
    script = (ROOT / "scripts" / "sql" / "00-init.sh").read_text()
    assert "01-platform.sql" in script
    assert "metabase_meta" in script
