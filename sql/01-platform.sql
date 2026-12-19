-- Local warehouse on one PostgreSQL instance.
-- Schemas: raw, staging, mart, kpi, metabase, app.
-- Metabase Open Source keeps its own tables in the metabase_meta database.
-- The metabase_reader role can read only the per-tenant views in schema metabase.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE ROLE simzy_app LOGIN PASSWORD :'analytics_db_password';
CREATE ROLE metabase_app LOGIN PASSWORD :'metabase_app_password';
CREATE ROLE metabase_reader LOGIN PASSWORD :'metabase_reader_password';

REVOKE ALL ON DATABASE simzy_data FROM PUBLIC;
GRANT CONNECT, CREATE, TEMP ON DATABASE simzy_data TO simzy_app;
GRANT CONNECT ON DATABASE simzy_data TO metabase_reader;
GRANT CONNECT, CREATE, TEMP ON DATABASE metabase_meta TO metabase_app;

GRANT simzy_app TO CURRENT_USER;
SET ROLE simzy_app;

CREATE SCHEMA raw;
CREATE SCHEMA staging;
CREATE SCHEMA mart;
CREATE SCHEMA kpi;
CREATE SCHEMA metabase;
CREATE SCHEMA app;

REVOKE ALL ON SCHEMA raw, staging, mart, kpi, app FROM PUBLIC;
GRANT USAGE ON SCHEMA metabase TO metabase_reader;

CREATE TABLE raw.tenants (
    tenant_id uuid PRIMARY KEY,
    name text NOT NULL,
    slug text NOT NULL,
    status integer NOT NULL,
    extracted_at timestamptz NOT NULL
);

CREATE TABLE raw.users (
    tenant_id uuid NOT NULL,
    user_id uuid NOT NULL,
    time_zone text,
    region text NOT NULL,
    country text NOT NULL,
    is_active boolean NOT NULL,
    is_deleted boolean NOT NULL,
    is_anonymous boolean NOT NULL,
    created_at timestamptz,
    last_login_at timestamptz,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, user_id),
    UNIQUE (user_id)
);

CREATE TABLE raw.courses (
    tenant_id uuid NOT NULL,
    course_id integer NOT NULL,
    name text,
    is_active boolean NOT NULL,
    is_deleted boolean NOT NULL,
    course_type integer,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, course_id),
    UNIQUE (course_id)
);

CREATE TABLE raw.activities (
    tenant_id uuid NOT NULL,
    activity_id integer NOT NULL,
    course_id integer,
    lesson_id integer,
    activity_type integer,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, activity_id),
    UNIQUE (activity_id)
);

CREATE TABLE raw.enrollments (
    tenant_id uuid NOT NULL,
    enrollment_id integer NOT NULL,
    user_id uuid NOT NULL,
    course_id integer NOT NULL,
    status integer NOT NULL,
    registered_at timestamptz,
    last_active_at timestamptz,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, enrollment_id),
    UNIQUE (enrollment_id)
);

CREATE TABLE raw.completions (
    tenant_id uuid NOT NULL,
    completion_id integer NOT NULL,
    user_id uuid NOT NULL,
    course_id integer NOT NULL,
    completed_at timestamptz,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, completion_id),
    UNIQUE (completion_id)
);

CREATE TABLE raw.learning_activity (
    tenant_id uuid NOT NULL,
    source_id text NOT NULL,
    activity_kind text NOT NULL,
    user_id uuid NOT NULL,
    course_id integer,
    lesson_id integer,
    occurred_at timestamptz,
    passed boolean,
    runtime_ms integer,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, source_id),
    UNIQUE (source_id)
);

CREATE TABLE raw.subscriptions (
    tenant_id uuid NOT NULL,
    subscription_id integer NOT NULL,
    user_id uuid NOT NULL,
    package_id integer,
    package_name text,
    price double precision,
    is_paid boolean NOT NULL,
    is_active boolean NOT NULL,
    start_date timestamptz,
    end_date timestamptz,
    cancelled_at timestamptz,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, subscription_id),
    UNIQUE (subscription_id)
);

CREATE TABLE raw.marketing_delivery (
    tenant_id uuid NOT NULL,
    delivery_id text NOT NULL,
    user_id uuid,
    campaign_id integer,
    automation_id integer,
    status text NOT NULL,
    sent_at timestamptz,
    opened_at timestamptz,
    clicked_at timestamptz,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, delivery_id),
    UNIQUE (delivery_id)
);

CREATE TABLE raw.ai_usage (
    tenant_id uuid NOT NULL,
    usage_key text NOT NULL,
    user_id uuid,
    prompt_section_id integer NOT NULL,
    usage_scope text NOT NULL,
    request_count bigint NOT NULL,
    daily_request_count bigint,
    monthly_request_count bigint,
    extracted_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, usage_key),
    UNIQUE (usage_key)
);

CREATE TABLE staging.tenants (LIKE raw.tenants INCLUDING ALL);
CREATE TABLE staging.users (LIKE raw.users INCLUDING ALL);
CREATE TABLE staging.courses (LIKE raw.courses INCLUDING ALL);
CREATE TABLE staging.activities (LIKE raw.activities INCLUDING ALL);
CREATE TABLE staging.enrollments (LIKE raw.enrollments INCLUDING ALL);
CREATE TABLE staging.completions (LIKE raw.completions INCLUDING ALL);
CREATE TABLE staging.learning_activity (LIKE raw.learning_activity INCLUDING ALL);
CREATE TABLE staging.subscriptions (LIKE raw.subscriptions INCLUDING ALL);
CREATE TABLE staging.marketing_delivery (LIKE raw.marketing_delivery INCLUDING ALL);
CREATE TABLE staging.ai_usage (LIKE raw.ai_usage INCLUDING ALL);

CREATE TABLE mart.tenants (LIKE raw.tenants INCLUDING ALL);
CREATE TABLE mart.users (LIKE raw.users INCLUDING ALL);
CREATE TABLE mart.courses (LIKE raw.courses INCLUDING ALL);
CREATE TABLE mart.activities (LIKE raw.activities INCLUDING ALL);
CREATE TABLE mart.enrollments (LIKE raw.enrollments INCLUDING ALL);
CREATE TABLE mart.completions (LIKE raw.completions INCLUDING ALL);
CREATE TABLE mart.learning_activity (LIKE raw.learning_activity INCLUDING ALL);
CREATE TABLE mart.subscriptions (LIKE raw.subscriptions INCLUDING ALL);
CREATE TABLE mart.marketing_delivery (LIKE raw.marketing_delivery INCLUDING ALL);
CREATE TABLE mart.ai_usage (LIKE raw.ai_usage INCLUDING ALL);

CREATE INDEX users_tenant_idx ON raw.users (tenant_id);
CREATE INDEX learning_activity_tenant_idx ON raw.learning_activity (tenant_id, occurred_at);
CREATE INDEX enrollments_tenant_idx ON raw.enrollments (tenant_id);
CREATE INDEX subscriptions_tenant_idx ON raw.subscriptions (tenant_id);
CREATE INDEX marketing_tenant_idx ON raw.marketing_delivery (tenant_id);

-- Empty until a document-search job writes embeddings. pgvector is local to this instance.
CREATE TABLE mart.document_embedding (
    tenant_id uuid NOT NULL,
    document_id text NOT NULL,
    embedding vector(768),
    PRIMARY KEY (tenant_id, document_id)
);

CREATE TABLE kpi.insight (
    id bigserial PRIMARY KEY,
    tenant_id uuid NOT NULL,
    insight_key text NOT NULL,
    severity text NOT NULL,
    title text NOT NULL,
    body text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, insight_key)
);

CREATE TABLE app.load_state (
    id integer PRIMARY KEY CHECK (id = 1),
    batch_ready boolean NOT NULL DEFAULT false,
    last_batch_at timestamptz
);

INSERT INTO app.load_state (id) VALUES (1);

CREATE TABLE app.extract_cursor (
    source text PRIMARY KEY,
    last_key text NOT NULL DEFAULT ''
);

CREATE TABLE app.webhooks (
    id uuid PRIMARY KEY,
    tenant_id uuid NOT NULL,
    url text NOT NULL,
    events text[] NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX webhooks_tenant_idx ON app.webhooks (tenant_id);

CREATE MATERIALIZED VIEW kpi.active_learners AS
SELECT tenant_id, COUNT(DISTINCT user_id)::bigint AS active_learners
FROM (
    SELECT tenant_id, user_id
    FROM mart.users
    WHERE is_active AND NOT is_deleted AND NOT is_anonymous
      AND last_login_at >= now() - interval '30 days'
    UNION
    SELECT tenant_id, user_id
    FROM mart.learning_activity
    WHERE occurred_at >= now() - interval '30 days'
) active
GROUP BY tenant_id;

CREATE UNIQUE INDEX active_learners_tenant_idx ON kpi.active_learners (tenant_id);

CREATE MATERIALIZED VIEW kpi.completion_rate AS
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
    FROM mart.enrollments e
    LEFT JOIN mart.completions c
      ON c.tenant_id = e.tenant_id
     AND c.user_id = e.user_id
     AND c.course_id = e.course_id
    GROUP BY e.tenant_id, e.user_id, e.course_id
) pairs
GROUP BY tenant_id;

CREATE UNIQUE INDEX completion_rate_tenant_idx ON kpi.completion_rate (tenant_id);

CREATE MATERIALIZED VIEW kpi.attempts AS
SELECT tenant_id, COUNT(*)::bigint AS attempts
FROM mart.learning_activity
GROUP BY tenant_id;

CREATE UNIQUE INDEX attempts_tenant_idx ON kpi.attempts (tenant_id);

CREATE MATERIALIZED VIEW kpi.passes AS
SELECT tenant_id, COUNT(*)::bigint AS passes
FROM mart.learning_activity
WHERE passed
GROUP BY tenant_id;

CREATE UNIQUE INDEX passes_tenant_idx ON kpi.passes (tenant_id);

CREATE MATERIALIZED VIEW kpi.paid_subscriptions AS
SELECT tenant_id, COUNT(*)::bigint AS paid_subscriptions
FROM mart.subscriptions
WHERE is_paid AND is_active AND cancelled_at IS NULL
  AND (end_date IS NULL OR end_date >= now())
GROUP BY tenant_id;

CREATE UNIQUE INDEX paid_subscriptions_tenant_idx ON kpi.paid_subscriptions (tenant_id);

CREATE MATERIALIZED VIEW kpi.campaign_deliveries AS
SELECT tenant_id, COUNT(*)::bigint AS deliveries
FROM mart.marketing_delivery
WHERE sent_at IS NOT NULL
GROUP BY tenant_id;

CREATE UNIQUE INDEX campaign_deliveries_tenant_idx ON kpi.campaign_deliveries (tenant_id);

CREATE FUNCTION app.rebuild_mart()
RETURNS void
LANGUAGE plpgsql
AS $body$
BEGIN
    TRUNCATE
        mart.tenants,
        mart.users,
        mart.courses,
        mart.activities,
        mart.enrollments,
        mart.completions,
        mart.learning_activity,
        mart.subscriptions,
        mart.marketing_delivery,
        mart.ai_usage;
    INSERT INTO mart.tenants SELECT * FROM raw.tenants;
    INSERT INTO mart.users SELECT * FROM raw.users;
    INSERT INTO mart.courses SELECT * FROM raw.courses;
    INSERT INTO mart.activities SELECT * FROM raw.activities;
    INSERT INTO mart.enrollments SELECT * FROM raw.enrollments;
    INSERT INTO mart.completions SELECT * FROM raw.completions;
    INSERT INTO mart.learning_activity SELECT * FROM raw.learning_activity;
    INSERT INTO mart.subscriptions SELECT * FROM raw.subscriptions;
    INSERT INTO mart.marketing_delivery SELECT * FROM raw.marketing_delivery;
    INSERT INTO mart.ai_usage SELECT * FROM raw.ai_usage;
END;
$body$;

CREATE FUNCTION app.refresh_kpis()
RETURNS void
LANGUAGE plpgsql
AS $body$
BEGIN
    REFRESH MATERIALIZED VIEW kpi.active_learners;
    REFRESH MATERIALIZED VIEW kpi.completion_rate;
    REFRESH MATERIALIZED VIEW kpi.attempts;
    REFRESH MATERIALIZED VIEW kpi.passes;
    REFRESH MATERIALIZED VIEW kpi.paid_subscriptions;
    REFRESH MATERIALIZED VIEW kpi.campaign_deliveries;
END;
$body$;

-- Fails the load when one source key is stored under two tenants.
CREATE FUNCTION app.assert_tenant_isolation()
RETURNS void
LANGUAGE plpgsql
AS $body$
DECLARE
    conflicts bigint;
BEGIN
    SELECT COUNT(*) INTO conflicts FROM (
        SELECT user_id::text AS source_key
        FROM (
            SELECT user_id, tenant_id FROM staging.users
            UNION ALL
            SELECT user_id, tenant_id FROM raw.users
        ) keys
        GROUP BY user_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT course_id::text
        FROM (
            SELECT course_id, tenant_id FROM staging.courses
            UNION ALL
            SELECT course_id, tenant_id FROM raw.courses
        ) keys
        GROUP BY course_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT activity_id::text
        FROM (
            SELECT activity_id, tenant_id FROM staging.activities
            UNION ALL
            SELECT activity_id, tenant_id FROM raw.activities
        ) keys
        GROUP BY activity_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT enrollment_id::text
        FROM (
            SELECT enrollment_id, tenant_id FROM staging.enrollments
            UNION ALL
            SELECT enrollment_id, tenant_id FROM raw.enrollments
        ) keys
        GROUP BY enrollment_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT user_id::text || '|' || course_id::text
        FROM (
            SELECT user_id, course_id, tenant_id FROM staging.enrollments
            UNION ALL
            SELECT user_id, course_id, tenant_id FROM raw.enrollments
        ) keys
        GROUP BY user_id, course_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT completion_id::text
        FROM (
            SELECT completion_id, tenant_id FROM staging.completions
            UNION ALL
            SELECT completion_id, tenant_id FROM raw.completions
        ) keys
        GROUP BY completion_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT user_id::text || '|' || course_id::text
        FROM (
            SELECT user_id, course_id, tenant_id FROM staging.completions
            UNION ALL
            SELECT user_id, course_id, tenant_id FROM raw.completions
        ) keys
        GROUP BY user_id, course_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT source_id
        FROM (
            SELECT source_id, tenant_id FROM staging.learning_activity
            UNION ALL
            SELECT source_id, tenant_id FROM raw.learning_activity
        ) keys
        GROUP BY source_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT subscription_id::text
        FROM (
            SELECT subscription_id, tenant_id FROM staging.subscriptions
            UNION ALL
            SELECT subscription_id, tenant_id FROM raw.subscriptions
        ) keys
        GROUP BY subscription_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT delivery_id
        FROM (
            SELECT delivery_id, tenant_id FROM staging.marketing_delivery
            UNION ALL
            SELECT delivery_id, tenant_id FROM raw.marketing_delivery
        ) keys
        GROUP BY delivery_id
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT usage_key
        FROM (
            SELECT usage_key, tenant_id FROM staging.ai_usage
            UNION ALL
            SELECT usage_key, tenant_id FROM raw.ai_usage
        ) keys
        GROUP BY usage_key
        HAVING COUNT(DISTINCT tenant_id) > 1

        UNION ALL
        SELECT document_id
        FROM mart.document_embedding
        GROUP BY document_id
        HAVING COUNT(DISTINCT tenant_id) > 1
    ) found;

    IF conflicts > 0 THEN
        RAISE EXCEPTION 'tenant isolation check failed: % key(s) appear under more than one tenant', conflicts;
    END IF;
END;
$body$;

CREATE FUNCTION metabase.publish_view(view_slug text, prefix text, body text)
RETURNS void
LANGUAGE plpgsql
AS $body$
DECLARE
    view_name text := prefix || '__' || view_slug;
BEGIN
    EXECUTE format('CREATE VIEW metabase.%I AS %s', view_name, body);
    EXECUTE format('GRANT SELECT ON metabase.%I TO metabase_reader', view_name);
END;
$body$;

CREATE FUNCTION metabase.refresh_tenant_views()
RETURNS void
LANGUAGE plpgsql
AS $body$
DECLARE
    rec record;
    old record;
    clean text;
    view_slug text;
BEGIN
    FOR old IN
        SELECT table_name
        FROM information_schema.views
        WHERE table_schema = 'metabase'
    LOOP
        EXECUTE format('DROP VIEW IF EXISTS metabase.%I', old.table_name);
    END LOOP;

    FOR rec IN SELECT tenant_id, slug FROM mart.tenants LOOP
        clean := trim(both '_' FROM regexp_replace(lower(coalesce(rec.slug, 'tenant')), '[^a-z0-9_]', '_', 'g'));
        IF clean = '' THEN
            clean := 'tenant';
        END IF;
        view_slug := clean || '_' || substr(replace(rec.tenant_id::text, '-', ''), 1, 8);

        PERFORM metabase.publish_view(view_slug, 'learners_by_country', format(
            'SELECT region, country, COUNT(*)::bigint AS user_count FROM mart.users WHERE tenant_id = %L::uuid AND is_active AND NOT is_deleted AND NOT is_anonymous GROUP BY region, country',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'learning_activity', format(
            'SELECT activity_kind, source_id, user_id, course_id, occurred_at, passed FROM mart.learning_activity WHERE tenant_id = %L::uuid',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'subscriptions', format(
            'SELECT subscription_id, user_id, package_name, is_paid, is_active, start_date, end_date FROM mart.subscriptions WHERE tenant_id = %L::uuid',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'campaign_deliveries', format(
            'SELECT delivery_id, status, sent_at, opened_at, clicked_at FROM mart.marketing_delivery WHERE tenant_id = %L::uuid',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'prompt_usage', format(
            'SELECT prompt_section_id, SUM(request_count)::bigint AS request_count FROM mart.ai_usage WHERE tenant_id = %L::uuid AND usage_scope = ''prompt_log'' GROUP BY prompt_section_id',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'kpi_active_learners', format(
            'SELECT active_learners FROM kpi.active_learners WHERE tenant_id = %L::uuid',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'kpi_completion_rate', format(
            'SELECT enrollments, completions, completion_rate FROM kpi.completion_rate WHERE tenant_id = %L::uuid',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'kpi_attempts', format(
            'SELECT attempts FROM kpi.attempts WHERE tenant_id = %L::uuid',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'kpi_passes', format(
            'SELECT passes FROM kpi.passes WHERE tenant_id = %L::uuid',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'kpi_paid_subscriptions', format(
            'SELECT paid_subscriptions FROM kpi.paid_subscriptions WHERE tenant_id = %L::uuid',
            rec.tenant_id));
        PERFORM metabase.publish_view(view_slug, 'kpi_campaign_deliveries', format(
            'SELECT deliveries FROM kpi.campaign_deliveries WHERE tenant_id = %L::uuid',
            rec.tenant_id));
    END LOOP;
END;
$body$;

RESET ROLE;

ALTER DEFAULT PRIVILEGES FOR ROLE simzy_app IN SCHEMA metabase
    GRANT SELECT ON TABLES TO metabase_reader;
