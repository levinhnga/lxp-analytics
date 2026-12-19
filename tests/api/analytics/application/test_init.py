import api.analytics.application


def test_analytics_application_package_imports():
    assert api.analytics.application.__name__ == "api.analytics.application"
