from api.analytics.domain.csv import rows_to_csv


def test_csv_neutralizes_formulas():
    assert rows_to_csv([{"name": "=cmd"}]).splitlines()[1] == "'=cmd"


def test_empty_rows_write_no_csv():
    assert rows_to_csv([]) == ""
