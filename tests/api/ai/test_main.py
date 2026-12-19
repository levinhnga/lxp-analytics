import api.ai.__main__ as ai_main
from api.ai.presentation.app import main


def test_ai_entrypoint_runs_the_http_app():
    assert ai_main.main is main
