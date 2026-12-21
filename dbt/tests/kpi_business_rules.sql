SELECT tenant_id, 'active_learners' AS metric
FROM {{ ref('active_learners') }}
WHERE active_learners IS NULL OR active_learners < 0
UNION ALL
SELECT tenant_id, 'attempts' AS metric
FROM {{ ref('attempts') }}
WHERE attempts IS NULL OR attempts < 0
UNION ALL
SELECT tenant_id, 'passes' AS metric
FROM {{ ref('passes') }}
WHERE passes IS NULL OR passes < 0
UNION ALL
SELECT tenant_id, 'paid_subscriptions' AS metric
FROM {{ ref('paid_subscriptions') }}
WHERE paid_subscriptions IS NULL OR paid_subscriptions < 0
UNION ALL
SELECT tenant_id, 'campaign_deliveries' AS metric
FROM {{ ref('campaign_deliveries') }}
WHERE deliveries IS NULL OR deliveries < 0
UNION ALL
SELECT tenant_id, 'completion_rate' AS metric
FROM {{ ref('completion_rate') }}
WHERE enrollments IS NULL OR enrollments < 0
   OR completions IS NULL OR completions < 0 OR completions > enrollments
   OR completion_rate IS NULL OR completion_rate < 0 OR completion_rate > 1
