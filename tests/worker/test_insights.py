from worker.insights import replace_insights, write_insights


def test_insight_writers_are_callables():
    assert callable(replace_insights)
    assert callable(write_insights)
