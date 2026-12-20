from api.intelligent.infrastructure.predict import predict_pass


def test_missing_model_returns_none(tmp_path):
    assert predict_pass(tmp_path, "attempt", 12) is None
