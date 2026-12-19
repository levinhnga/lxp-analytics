from pipeline.timezone_location import resolve


def test_timezone_matches_lxp_rules():
    assert resolve(None) == ("Asia", "Vietnam")
    assert resolve("Asia/Ho_Chi_Minh") == ("Asia", "Vietnam")
    assert resolve("America/New_York") == ("Americas", "United States")
    assert resolve("Australia/Sydney") == ("Oceania", "Australia")
