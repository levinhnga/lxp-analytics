from api.analytics.infrastructure.models import ai_usage, learning_activity, users


def test_mart_models_keep_tenant_and_omit_sensitive_columns():
    for table in (users, learning_activity, ai_usage):
        names = {column.name for column in table.columns}
        assert table.schema == "mart"
        assert "tenant_id" in names
        assert "email" not in names
        assert "sourcecode" not in names
        assert "userprompt" not in names
