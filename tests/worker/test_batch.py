import pytest

from worker.batch import run_batch, run_incremental


def test_batch_requires_the_lxp_connection(settings):
    with pytest.raises(RuntimeError, match="LXP_SQL_CONNECTION"):
        run_batch(settings)


def test_incremental_requires_the_lxp_connection(settings):
    with pytest.raises(RuntimeError, match="LXP_SQL_CONNECTION"):
        run_incremental(settings, {"type": "incremental"})
