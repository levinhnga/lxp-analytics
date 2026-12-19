from worker.serve import handle_job, serve


def test_unknown_job_is_skipped(settings):
    handle_job(settings, {"type": "unknown"})


def test_serve_is_callable():
    assert callable(serve)
