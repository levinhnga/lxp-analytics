from sqlalchemy.dialects import postgresql

from api.analytics.infrastructure.queries import (
    campaign_deliveries_stmt,
    learners_by_country_stmt,
    learning_activity_stmt,
    prompt_usage_stmt,
    subscriptions_stmt,
)
from tests.conftest import NOW, TENANT


def _sql(statement) -> str:
    return str(statement.compile(dialect=postgresql.dialect())).lower()


def test_dataset_sql_is_tenant_scoped_and_omits_sensitive_columns():
    statements = (
        learners_by_country_stmt(TENANT, NOW),
        learning_activity_stmt(TENANT, NOW, 10, 0),
        subscriptions_stmt(TENANT, 10, 0),
        campaign_deliveries_stmt(TENANT, 10, 0),
        prompt_usage_stmt(TENANT),
    )
    for statement in statements:
        compiled = _sql(statement)
        assert "tenant_id" in compiled
        assert "email" not in compiled
        assert "sourcecode" not in compiled
        assert "userprompt" not in compiled
