SELECT tenant_id, COUNT(DISTINCT user_id) AS active_learners
FROM {{ source('mart', 'users') }}
WHERE is_active
  AND NOT is_deleted
  AND NOT is_anonymous
  AND last_login_at >= current_timestamp - interval '30 days'
GROUP BY tenant_id
