import pytest

from worker.batch import run_batch


def test_batch_requires_the_lxp_connection(settings):
    with pytest.raises(RuntimeError, match="LXP_SQL_CONNECTION"):
        run_batch(settings)
