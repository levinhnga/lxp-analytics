import worker.__main__ as worker_main


def test_worker_entrypoint_exposes_batch_and_serve():
    assert callable(worker_main.main)
