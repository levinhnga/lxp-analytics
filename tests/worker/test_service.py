from worker.service import handle_job, poll_outbox, run_batch, run_incremental, serve


def test_service_reexports_the_worker_entrypoints():
    assert callable(run_batch)
    assert callable(run_incremental)
    assert callable(poll_outbox)
    assert callable(handle_job)
    assert callable(serve)
