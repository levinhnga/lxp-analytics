from __future__ import annotations

QUERIES = {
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


def read_named_dataset(reader, tenant_id: str, name: str, limit: int = 20) -> list[dict]:
    statement = QUERIES.get(name)
    if statement is None:
        raise PermissionError("dataset is not available")
    bounded = max(1, min(int(limit), 50))
    return reader(statement, tenant_id, bounded)
