import api.ai


def test_ai_package_imports():
    assert api.ai.__name__ == "api.ai"
