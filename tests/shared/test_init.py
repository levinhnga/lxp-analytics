import shared


def test_shared_package_imports():
    assert shared.__name__ == "shared"
