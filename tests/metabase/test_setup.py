from metabase.setup import setup


def test_setup_skips_without_metabase_passwords(settings, capsys):
    assert setup(settings) == 0
    assert "Dashboards were not created" in capsys.readouterr().out
