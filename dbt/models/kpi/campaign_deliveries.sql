{{ config(indexes=[{'columns': ['tenant_id'], 'unique': true}]) }}

SELECT tenant_id, COUNT(*)::bigint AS deliveries
FROM {{ source('mart', 'marketing_delivery') }}
WHERE sent_at IS NOT NULL
GROUP BY tenant_id
