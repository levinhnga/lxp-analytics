from __future__ import annotations

from datetime import datetime

from api.analytics.domain.payloads import (
    activity_payload,
    country_payload,
    delivery_payload,
    prompt_usage_payload,
    subscription_payload,
)
from api.analytics.infrastructure.queries import (
    ACTIVITY_SQL,
    DELIVERIES_SQL,
    LEARNERS_SQL,
    PROMPT_USAGE_SQL,
    SUBSCRIPTIONS_SQL,
)
from shared.postgres import fetch_rows


class PostgresDatasetStore:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def learners_by_country(self, tenant_id: str, reference: datetime | None) -> dict:
        rows = fetch_rows(self.dsn, LEARNERS_SQL, (tenant_id, reference, reference))
        return country_payload(rows)

    def learning_activity(self, tenant_id: str, reference: datetime | None, limit: int, offset: int) -> dict:
        rows = fetch_rows(self.dsn, ACTIVITY_SQL, (tenant_id, reference, reference, limit, offset))
        return activity_payload(rows)

    def subscriptions(self, tenant_id: str, limit: int, offset: int) -> dict:
        return subscription_payload(fetch_rows(self.dsn, SUBSCRIPTIONS_SQL, (tenant_id, limit, offset)))

    def campaign_deliveries(self, tenant_id: str, limit: int, offset: int) -> dict:
        return delivery_payload(fetch_rows(self.dsn, DELIVERIES_SQL, (tenant_id, limit, offset)))

    def prompt_usage(self, tenant_id: str) -> dict:
        return prompt_usage_payload(fetch_rows(self.dsn, PROMPT_USAGE_SQL, (tenant_id,)))
