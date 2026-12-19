SELECT tenant_id, COUNT(*)::bigint AS passes
FROM {{ source('mart', 'learning_activity') }}
WHERE passed
GROUP BY tenant_id
