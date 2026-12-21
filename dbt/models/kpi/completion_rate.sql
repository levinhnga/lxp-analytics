{{ config(indexes=[{'columns': ['tenant_id'], 'unique': true}]) }}

SELECT
    tenant_id,
    COUNT(*)::bigint AS enrollments,
    COUNT(*) FILTER (WHERE completed)::bigint AS completions,
    CASE
        WHEN COUNT(*) = 0 THEN 0::numeric
        ELSE ROUND((COUNT(*) FILTER (WHERE completed))::numeric / COUNT(*), 4)
    END AS completion_rate
FROM (
    SELECT
        e.tenant_id,
        e.user_id,
        e.course_id,
        BOOL_OR(c.completion_id IS NOT NULL) AS completed
    FROM {{ source('mart', 'enrollments') }} e
    LEFT JOIN {{ source('mart', 'completions') }} c
      ON c.tenant_id = e.tenant_id
     AND c.user_id = e.user_id
     AND c.course_id = e.course_id
    GROUP BY e.tenant_id, e.user_id, e.course_id
) pairs
GROUP BY tenant_id
