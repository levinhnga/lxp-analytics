from api.analytics.infrastructure.datasets import (
    ACTIVITY_SQL,
    DELIVERIES_SQL,
    LEARNERS_SQL,
    PROMPT_USAGE_SQL,
    SUBSCRIPTIONS_SQL,
)


def test_dataset_sql_is_tenant_scoped_and_omits_sensitive_columns():
    for statement in (LEARNERS_SQL, ACTIVITY_SQL, SUBSCRIPTIONS_SQL, DELIVERIES_SQL, PROMPT_USAGE_SQL):
        lowered = statement.lower()
        assert "tenant_id" in lowered
        assert "email" not in lowered
        assert "sourcecode" not in lowered
        assert "userprompt" not in lowered
