import pytest

from worker.service import handle_job, poll_outbox, run_batch, run_incremental


def test_batch_requires_the_lxp_connection(settings):
    with pytest.raises(RuntimeError, match="LXP_SQL_CONNECTION"):
        run_batch(settings)


def test_incremental_requires_the_lxp_connection(settings):
    with pytest.raises(RuntimeError, match="LXP_SQL_CONNECTION"):
        run_incremental(settings, {"type": "incremental"})


def test_outbox_poll_stays_idle_without_connections(settings):
    assert poll_outbox(settings) == 0


def test_unknown_job_is_skipped(settings):
    handle_job(settings, {"type": "unknown"})
