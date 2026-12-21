from __future__ import annotations

QUERIES = {
    "mart.course_summary": """
        SELECT COUNT(*) FILTER (WHERE NOT is_deleted)::bigint AS courses,
               COUNT(*) FILTER (WHERE NOT is_deleted AND is_active)::bigint AS active_courses,
               (SELECT last_batch_at FROM app.load_state WHERE id = 1) AS snapshot_at
        FROM mart.courses
        WHERE tenant_id = %s
        LIMIT %s
    """,
    "mart.course_creation_summary": """
        SELECT
               COUNT(*) FILTER (WHERE NOT is_deleted AND created_at IS NULL)::bigint AS unknown_created_at,
               CASE WHEN COUNT(*) FILTER (WHERE NOT is_deleted AND created_at IS NULL) > 0 THEN NULL
                    ELSE COUNT(*) FILTER (
                        WHERE NOT is_deleted AND created_at >= now() - interval '30 days' AND created_at <= now()
                    ) END::bigint AS courses_created_last_30_days,
               now() - interval '30 days' AS period_start,
               now() AS period_end,
               (SELECT last_batch_at FROM app.load_state WHERE id = 1) AS snapshot_at
        FROM mart.courses
        WHERE tenant_id = %s
        LIMIT %s
    """,
    "mart.course_performance": """
        WITH params AS (
            SELECT %s::uuid AS tenant_id, %s::integer AS row_limit
        ), enrolled AS (
            SELECT DISTINCT e.tenant_id, e.course_id, e.user_id
            FROM mart.enrollments e JOIN params p ON e.tenant_id = p.tenant_id
        ), completed AS (
            SELECT DISTINCT c.tenant_id, c.course_id, c.user_id
            FROM mart.completions c JOIN params p ON c.tenant_id = p.tenant_id
        )
        SELECT c.course_id, c.name, c.is_active, c.created_at,
               COUNT(e.user_id)::bigint AS enrollments,
               COUNT(d.user_id)::bigint AS completions,
               (SELECT last_batch_at FROM app.load_state WHERE id = 1) AS snapshot_at
        FROM mart.courses c
        JOIN params p ON c.tenant_id = p.tenant_id
        LEFT JOIN enrolled e ON e.tenant_id = c.tenant_id AND e.course_id = c.course_id
        LEFT JOIN completed d ON d.tenant_id = e.tenant_id
            AND d.course_id = e.course_id AND d.user_id = e.user_id
        WHERE NOT c.is_deleted
        GROUP BY c.course_id, c.name, c.is_active, c.created_at
        ORDER BY enrollments DESC, c.course_id
        LIMIT (SELECT row_limit FROM params)
    """,
    "mart.learners_by_country": """
        SELECT region, country, COUNT(*)::bigint AS learners,
               (SELECT last_batch_at FROM app.load_state WHERE id = 1) AS snapshot_at
        FROM mart.users
        WHERE tenant_id = %s AND is_active AND NOT is_deleted AND NOT is_anonymous
        GROUP BY region, country
        ORDER BY learners DESC, region, country
        LIMIT %s
    """,
    "mart.activity_summary": """
        SELECT COUNT(*)::bigint AS activity_records,
               COUNT(*) FILTER (WHERE passed)::bigint AS passed_records,
               COUNT(DISTINCT user_id)::bigint AS learners_with_activity,
               COUNT(*) FILTER (
                   WHERE occurred_at >= now() - interval '30 days' AND occurred_at <= now()
               )::bigint AS activity_records_last_30_days,
               now() - interval '30 days' AS period_start,
               now() AS period_end,
               (SELECT last_batch_at FROM app.load_state WHERE id = 1) AS snapshot_at
        FROM mart.learning_activity
        WHERE tenant_id = %s
        LIMIT %s
    """,
    "mart.campaign_summary": """
        SELECT COUNT(*)::bigint AS delivery_records,
               COUNT(*) FILTER (WHERE sent_at IS NOT NULL)::bigint AS sent,
               COUNT(*) FILTER (WHERE opened_at IS NOT NULL)::bigint AS opened,
               COUNT(*) FILTER (WHERE clicked_at IS NOT NULL)::bigint AS clicked,
               (SELECT last_batch_at FROM app.load_state WHERE id = 1) AS snapshot_at
        FROM mart.marketing_delivery
        WHERE tenant_id = %s
        LIMIT %s
    """,
    "mart.learning_activity": """
        SELECT activity_kind, source_id, occurred_at, passed, runtime_ms
        FROM mart.learning_activity
        WHERE tenant_id = %s
        ORDER BY occurred_at DESC NULLS LAST
        LIMIT %s
    """,
    "mart.enrollments": """
        SELECT user_id::text AS user_id, course_id, status, registered_at
        FROM mart.enrollments
        WHERE tenant_id = %s
        ORDER BY registered_at DESC NULLS LAST
        LIMIT %s
    """,
    "mart.subscriptions": """
        SELECT package_name, is_paid, is_active, start_date, end_date
        FROM mart.subscriptions
        WHERE tenant_id = %s
        ORDER BY start_date DESC NULLS LAST
        LIMIT %s
    """,
    "mart.marketing_delivery": """
        SELECT status, sent_at, opened_at, clicked_at
        FROM mart.marketing_delivery
        WHERE tenant_id = %s
        ORDER BY sent_at DESC NULLS LAST
        LIMIT %s
    """,
    "mart.ai_usage": """
        SELECT usage_scope, prompt_section_id, request_count
        FROM mart.ai_usage
        WHERE tenant_id = %s
        ORDER BY request_count DESC
        LIMIT %s
    """,
    "kpi.active_learners": "SELECT active_learners FROM kpi.active_learners WHERE tenant_id = %s LIMIT %s",
    "kpi.active_learners_today": """
        WITH params AS (
            SELECT %s::uuid AS tenant_id, %s::integer AS row_limit
        ), bounds AS (
            SELECT date_trunc('day', now() AT TIME ZONE 'UTC') AT TIME ZONE 'UTC' AS period_start,
                   (date_trunc('day', now() AT TIME ZONE 'UTC') + interval '1 day') AT TIME ZONE 'UTC' AS period_end
        ), active AS (
            SELECT u.user_id
            FROM mart.users u CROSS JOIN params p CROSS JOIN bounds b
            WHERE u.tenant_id = p.tenant_id AND u.is_active AND NOT u.is_deleted AND NOT u.is_anonymous
              AND u.last_login_at >= b.period_start AND u.last_login_at < b.period_end
              AND u.last_login_at <= now()
            UNION
            SELECT a.user_id
            FROM mart.learning_activity a CROSS JOIN params p CROSS JOIN bounds b
            WHERE a.tenant_id = p.tenant_id
              AND a.occurred_at >= b.period_start AND a.occurred_at < b.period_end
              AND a.occurred_at <= now()
        )
        SELECT COUNT(active.user_id)::bigint AS active_learners,
               b.period_start,
               (SELECT last_batch_at FROM app.load_state WHERE id = 1) AS snapshot_at
        FROM bounds b LEFT JOIN active ON TRUE
        GROUP BY b.period_start
        LIMIT (SELECT row_limit FROM params)
    """,
    "kpi.completion_rate": "SELECT enrollments, completions, completion_rate FROM kpi.completion_rate WHERE tenant_id = %s LIMIT %s",
    "kpi.attempts": "SELECT attempts FROM kpi.attempts WHERE tenant_id = %s LIMIT %s",
    "kpi.passes": "SELECT passes FROM kpi.passes WHERE tenant_id = %s LIMIT %s",
    "kpi.paid_subscriptions": "SELECT paid_subscriptions FROM kpi.paid_subscriptions WHERE tenant_id = %s LIMIT %s",
    "kpi.campaign_deliveries": "SELECT deliveries FROM kpi.campaign_deliveries WHERE tenant_id = %s LIMIT %s",
    "kpi.insight": """
        SELECT insight_key, severity, title, body, created_at
        FROM kpi.insight
        WHERE tenant_id = %s
        ORDER BY created_at DESC
        LIMIT %s
    """,
}

SNAPSHOT_SUMMARIES = frozenset({
    "mart.course_summary",
    "mart.course_creation_summary",
    "mart.course_performance",
    "mart.learners_by_country",
    "mart.activity_summary",
    "mart.campaign_summary",
})

NO_SNAPSHOT = "The warehouse has not completed a sync."
INCOMPLETE_COURSE_DATES = "Course creation dates are incomplete."


def summary_unavailability(name: str, rows: list[dict]) -> str | None:
    if name in SNAPSHOT_SUMMARIES and rows and rows[0]["snapshot_at"] is None:
        return NO_SNAPSHOT
    if name == "mart.course_creation_summary" and rows and rows[0]["courses_created_last_30_days"] is None:
        return INCOMPLETE_COURSE_DATES
    return None


def read_named_dataset(reader, tenant_id: str, name: str, limit: int = 20) -> list[dict]:
    statement = QUERIES.get(name)
    if statement is None:
        raise PermissionError("dataset is not available")
    bounded = max(1, min(int(limit), 50))
    rows = reader(statement, tenant_id, bounded)
    reason = summary_unavailability(name, rows)
    if reason:
        return [{"status": "unavailable", "reason": reason}]
    return rows
