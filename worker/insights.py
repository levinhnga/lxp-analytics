from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from worker.insight_rules import SUGGESTION, build_insights

__all__ = ["SUGGESTION", "build_insights", "replace_insights", "write_insights"]


def replace_insights(connection, tenant_ids: list[str], insights: list[dict]) -> None:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for insight in insights:
        grouped[str(insight["tenant_id"])].append(insight)
    with connection.cursor() as cursor:
        for tenant in tenant_ids:
            rows = grouped.get(str(tenant), [])
            keys = [row["insight_key"] for row in rows]
            for row in rows:
                cursor.execute(
                    """
                    INSERT INTO kpi.insight (tenant_id, insight_key, severity, title, body)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (tenant_id, insight_key)
                    DO UPDATE SET severity = EXCLUDED.severity, title = EXCLUDED.title,
                                  body = EXCLUDED.body, created_at = now()
                    """,
                    (row["tenant_id"], row["insight_key"], row["severity"], row["title"], row["body"]),
                )
            if keys:
                cursor.execute(
                    "DELETE FROM kpi.insight WHERE tenant_id = %s AND insight_key <> ALL(%s)",
                    (tenant, keys),
                )
            else:
                cursor.execute("DELETE FROM kpi.insight WHERE tenant_id = %s", (tenant,))


def write_insights(connection, cutoff: float, inactivity_days: int, ending_days: int, now: datetime | None = None) -> int:
    from psycopg.rows import dict_row

    moment = now or datetime.now(timezone.utc)
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute("SELECT tenant_id::text AS tenant_id FROM mart.tenants")
        tenants = [row["tenant_id"] for row in cursor.fetchall()]
        cursor.execute(
            "SELECT tenant_id::text AS tenant_id, user_id::text AS user_id, occurred_at FROM mart.learning_activity"
        )
        activity = list(cursor.fetchall())
        cursor.execute(
            "SELECT tenant_id::text AS tenant_id, user_id::text AS user_id, course_id FROM mart.enrollments"
        )
        enrollments = list(cursor.fetchall())
        cursor.execute(
            "SELECT tenant_id::text AS tenant_id, user_id::text AS user_id, course_id FROM mart.completions"
        )
        completions = list(cursor.fetchall())
        cursor.execute(
            """
            SELECT tenant_id::text AS tenant_id, end_date, is_paid, is_active, cancelled_at
            FROM mart.subscriptions
            """
        )
        subscriptions = list(cursor.fetchall())
    insights = build_insights(
        activity, enrollments, completions, subscriptions, moment, cutoff, inactivity_days, ending_days
    )
    replace_insights(connection, tenants, insights)
    return len(insights)
