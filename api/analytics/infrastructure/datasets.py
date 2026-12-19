from __future__ import annotations

from datetime import datetime

from api.analytics.domain.payloads import (
    activity_payload,
    country_payload,
    delivery_payload,
    prompt_usage_payload,
    subscription_payload,
)

LEARNERS_SQL = """
SELECT region, country, COUNT(*)::int AS user_count
FROM mart.users
WHERE tenant_id = %s
  AND is_active
  AND NOT is_deleted
  AND NOT is_anonymous
  AND (%s::timestamptz IS NULL OR last_login_at >= %s::timestamptz)
GROUP BY region, country
ORDER BY user_count DESC, region, country
"""

ACTIVITY_SQL = """
SELECT source_id, activity_kind, user_id::text AS user_id, course_id, lesson_id,
       occurred_at, passed, runtime_ms
FROM mart.learning_activity
WHERE tenant_id = %s
  AND (%s::timestamptz IS NULL OR occurred_at >= %s::timestamptz)
ORDER BY occurred_at DESC NULLS LAST
LIMIT %s OFFSET %s
"""

SUBSCRIPTIONS_SQL = """
SELECT subscription_id, user_id::text AS user_id, package_name, is_paid, is_active,
       start_date, end_date, cancelled_at
FROM mart.subscriptions
WHERE tenant_id = %s
ORDER BY start_date DESC NULLS LAST
LIMIT %s OFFSET %s
"""

DELIVERIES_SQL = """
SELECT delivery_id, campaign_id, status, sent_at, opened_at, clicked_at
FROM mart.marketing_delivery
WHERE tenant_id = %s
ORDER BY sent_at DESC NULLS LAST
LIMIT %s OFFSET %s
"""

PROMPT_USAGE_SQL = """
SELECT prompt_section_id, SUM(request_count)::bigint AS request_count
FROM mart.ai_usage
WHERE tenant_id = %s
  AND usage_scope = 'prompt_log'
GROUP BY prompt_section_id
ORDER BY request_count DESC, prompt_section_id
"""


class PostgresDatasetStore:
    def __init__(self, dsn: str):
        self.dsn = dsn

    def learners_by_country(self, tenant_id: str, reference: datetime | None) -> dict:
        rows = self._rows(LEARNERS_SQL, (tenant_id, reference, reference))
        return country_payload(rows)

    def learning_activity(self, tenant_id: str, reference: datetime | None, limit: int, offset: int) -> dict:
        rows = self._rows(ACTIVITY_SQL, (tenant_id, reference, reference, limit, offset))
        return activity_payload(rows)

    def subscriptions(self, tenant_id: str, limit: int, offset: int) -> dict:
        return subscription_payload(self._rows(SUBSCRIPTIONS_SQL, (tenant_id, limit, offset)))

    def campaign_deliveries(self, tenant_id: str, limit: int, offset: int) -> dict:
        return delivery_payload(self._rows(DELIVERIES_SQL, (tenant_id, limit, offset)))

    def prompt_usage(self, tenant_id: str) -> dict:
        return prompt_usage_payload(self._rows(PROMPT_USAGE_SQL, (tenant_id,)))

    def _rows(self, statement: str, params: tuple) -> list[dict]:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute(statement, params)
                return list(cursor.fetchall())
