from __future__ import annotations

from datetime import datetime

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
SELECT delivery_id, status, sent_at, opened_at, clicked_at
FROM mart.marketing_delivery
WHERE tenant_id = %s
ORDER BY sent_at DESC NULLS LAST
LIMIT %s OFFSET %s
"""


def country_payload(rows: list[dict]) -> dict:
    countries = [
        {"region": row["region"], "country": row["country"], "userCount": int(row["user_count"])}
        for row in rows
    ]
    return {"totalUsers": sum(item["userCount"] for item in countries), "countries": countries}


def activity_payload(rows: list[dict]) -> dict:
    return {
        "rows": [
            {
                "sourceId": row["source_id"],
                "activityKind": row["activity_kind"],
                "userId": row["user_id"],
                "courseId": row["course_id"],
                "lessonId": row["lesson_id"],
                "occurredAt": _iso(row["occurred_at"]),
                "passed": row["passed"],
                "runtimeMs": row["runtime_ms"],
            }
            for row in rows
        ]
    }


def subscription_payload(rows: list[dict]) -> dict:
    return {
        "rows": [
            {
                "subscriptionId": row["subscription_id"],
                "userId": row["user_id"],
                "packageName": row["package_name"],
                "isPaid": row["is_paid"],
                "isActive": row["is_active"],
                "startDate": _iso(row["start_date"]),
                "endDate": _iso(row["end_date"]),
                "cancelledAt": _iso(row["cancelled_at"]),
            }
            for row in rows
        ]
    }


def delivery_payload(rows: list[dict]) -> dict:
    return {
        "rows": [
            {
                "deliveryId": row["delivery_id"],
                "status": row["status"],
                "sentAt": _iso(row["sent_at"]),
                "openedAt": _iso(row["opened_at"]),
                "clickedAt": _iso(row["clicked_at"]),
            }
            for row in rows
        ]
    }


def _iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)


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

    def _rows(self, statement: str, params: tuple) -> list[dict]:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(self.dsn, row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute(statement, params)
                return list(cursor.fetchall())
