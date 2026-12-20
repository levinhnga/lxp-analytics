from __future__ import annotations

from datetime import datetime

from sqlalchemy import create_engine

from api.analytics.domain.payloads import (
    activity_payload,
    country_payload,
    delivery_payload,
    prompt_usage_payload,
    subscription_payload,
)
from api.analytics.infrastructure.queries import (
    campaign_deliveries_stmt,
    learners_by_country_stmt,
    learning_activity_stmt,
    prompt_usage_stmt,
    subscriptions_stmt,
)


class PostgresDatasetStore:
    def __init__(self, dsn: str):
        self.dsn = dsn
        self.engine = create_engine(_sqlalchemy_url(dsn))

    def learners_by_country(self, tenant_id: str, reference: datetime | None) -> dict:
        return country_payload(self._rows(learners_by_country_stmt(tenant_id, reference)))

    def learning_activity(self, tenant_id: str, reference: datetime | None, limit: int, offset: int) -> dict:
        return activity_payload(self._rows(learning_activity_stmt(tenant_id, reference, limit, offset)))

    def subscriptions(self, tenant_id: str, limit: int, offset: int) -> dict:
        return subscription_payload(self._rows(subscriptions_stmt(tenant_id, limit, offset)))

    def campaign_deliveries(self, tenant_id: str, limit: int, offset: int) -> dict:
        return delivery_payload(self._rows(campaign_deliveries_stmt(tenant_id, limit, offset)))

    def prompt_usage(self, tenant_id: str) -> dict:
        return prompt_usage_payload(self._rows(prompt_usage_stmt(tenant_id)))

    def _rows(self, statement) -> list[dict]:
        with self.engine.connect() as connection:
            return [dict(row._mapping) for row in connection.execute(statement)]


def _sqlalchemy_url(dsn: str) -> str:
    if dsn.startswith("postgresql://"):
        return "postgresql+psycopg://" + dsn.removeprefix("postgresql://")
    return dsn
