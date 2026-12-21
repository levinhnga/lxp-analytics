{{ config(indexes=[{'columns': ['tenant_id'], 'unique': true}]) }}

SELECT tenant_id, COUNT(*)::bigint AS paid_subscriptions
FROM {{ source('mart', 'subscriptions') }}
WHERE is_paid AND is_active AND cancelled_at IS NULL
  AND (end_date IS NULL OR end_date >= current_timestamp)
GROUP BY tenant_id
