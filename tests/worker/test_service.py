from worker.service import handle_job, run_batch, serve


def test_service_reexports_the_worker_entrypoints():
    assert callable(run_batch)
    assert callable(handle_job)
    assert callable(serve)
