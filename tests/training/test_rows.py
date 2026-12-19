from training.rows import load_rows


def test_training_rows_loader_is_callable():
    assert callable(load_rows)
