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
