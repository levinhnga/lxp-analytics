import pytest

from pipeline.tables import TABLES, TABLES_BY_NAME, assert_safe_records


def test_table_specs_cover_the_warehouse_frames():
    names = {spec.name for spec in TABLES}
    assert names == {
        "tenants",
        "users",
        "courses",
        "activities",
        "enrollments",
        "completions",
        "learning_activity",
        "subscriptions",
        "marketing_delivery",
        "ai_usage",
    }
    assert TABLES_BY_NAME["users"].key == ("user_id",)


def test_sensitive_columns_are_refused():
    with pytest.raises(ValueError, match="sensitive"):
        assert_safe_records([{"email": "person@example.com"}])
    assert_safe_records([{"user_id": "1", "tenant_id": "t"}])
