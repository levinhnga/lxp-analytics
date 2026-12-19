import training.__main__ as training_main
from training.train import main


def test_training_entrypoint_runs_train_main():
    assert training_main.main is main
