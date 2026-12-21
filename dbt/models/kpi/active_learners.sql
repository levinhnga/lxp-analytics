{{ config(indexes=[{'columns': ['tenant_id'], 'unique': true}]) }}

SELECT tenant_id, COUNT(DISTINCT user_id)::bigint AS active_learners
FROM (
    SELECT tenant_id, user_id
    FROM {{ source('mart', 'users') }}
    WHERE is_active
      AND NOT is_deleted
      AND NOT is_anonymous
      AND last_login_at >= current_timestamp - interval '30 days'
    UNION
    SELECT tenant_id, user_id
    FROM {{ source('mart', 'learning_activity') }}
    WHERE occurred_at >= current_timestamp - interval '30 days'
) active
GROUP BY tenant_id
