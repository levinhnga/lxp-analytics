import api.analytics.__main__ as analytics_main
from api.analytics.presentation.app import main


def test_analytics_entrypoint_runs_the_http_app():
    assert analytics_main.main is main
