from training.train import main, train, training_decision


def test_model_training_skips_until_labels_are_stable():
    assert training_decision([{"passed": True, "runtime_ms": 1}]) == "skip"
    rows = [{"passed": index % 2 == 0, "runtime_ms": index, "activity_kind": "attempt"} for index in range(60)]
    assert training_decision(rows) == "train"


def test_train_writes_nothing_when_labels_are_unstable(tmp_path):
    destination = tmp_path / "activity.joblib"
    assert train([{"passed": True, "runtime_ms": 1}], destination) == "skip"
    assert not destination.exists()


def test_train_main_skips_without_postgres(monkeypatch, capsys):
    class FakeSettings:
        postgres_dsn = ""

    monkeypatch.setattr("shared.config.settings.Settings.load", classmethod(lambda cls: FakeSettings()))
    assert main() == 0
    assert "POSTGRES_DSN is not set" in capsys.readouterr().out
