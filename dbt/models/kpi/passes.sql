{{ config(indexes=[{'columns': ['tenant_id'], 'unique': true}]) }}

SELECT tenant_id, COUNT(*)::bigint AS passes
FROM {{ source('mart', 'learning_activity') }}
WHERE passed
GROUP BY tenant_id
