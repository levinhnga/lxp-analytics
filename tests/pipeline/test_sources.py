from pipeline.queries import ALL_SQL
from pipeline.sources import INCREMENTAL_TABLES, SOURCES


def test_every_extract_query_has_a_paged_source():
    assert {source.statement for source in SOURCES} == set(ALL_SQL)
    assert INCREMENTAL_TABLES == {"learning_activity"}
    assert all(source.keys for source in SOURCES)
