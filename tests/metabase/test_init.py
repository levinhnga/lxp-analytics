import metabase


def test_metabase_package_imports():
    assert metabase.__name__ == "metabase"
