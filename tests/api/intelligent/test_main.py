import api.intelligent.__main__ as intelligent_main
from api.intelligent.presentation.app import main


def test_intelligent_entrypoint_runs_the_http_app():
    assert intelligent_main.main is main
