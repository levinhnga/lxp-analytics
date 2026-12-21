from pipeline.embed import main


def test_embed_skips_when_postgres_is_not_configured(monkeypatch, capsys):
    class FakeSettings:
        postgres_dsn = ""

    monkeypatch.setattr("shared.config.settings.Settings.load", classmethod(lambda cls: FakeSettings()))
    assert main() == 0
    assert "POSTGRES_DSN is not set" in capsys.readouterr().out
