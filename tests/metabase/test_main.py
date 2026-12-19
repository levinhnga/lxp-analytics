import metabase.__main__ as metabase_main
from metabase.setup import main


def test_metabase_entrypoint_runs_setup():
    assert metabase_main.main is main
