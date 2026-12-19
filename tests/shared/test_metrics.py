from shared.metrics import LOADS, REQUESTS


def test_metric_labels_cover_service_and_load_result():
    assert REQUESTS._labelnames == ("service", "method", "path", "status")
    assert LOADS._labelnames == ("result",)
