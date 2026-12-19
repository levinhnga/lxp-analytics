from api.analytics.presentation.csv_response import csv_response


def test_csv_response_sets_the_download_name():
    response = csv_response("learners-by-country.csv", [{"country": "Vietnam"}])
    assert response.media_type == "text/csv"
    assert "learners-by-country.csv" in response.headers["content-disposition"]
