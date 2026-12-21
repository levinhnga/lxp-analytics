{{ config(indexes=[{'columns': ['tenant_id'], 'unique': true}]) }}

SELECT tenant_id, COUNT(*)::bigint AS attempts
FROM {{ source('mart', 'learning_activity') }}
GROUP BY tenant_id
