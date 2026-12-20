-- Run against an existing warehouse as its owner, with ON_ERROR_STOP enabled.
BEGIN;
SET LOCAL lock_timeout = '10s';
SET LOCAL ROLE simzy_app;

DO $migration$
DECLARE
    names text[] := ARRAY[
        'tenants', 'users', 'courses', 'activities', 'enrollments',
        'completions', 'learning_activity', 'subscriptions',
        'marketing_delivery', 'ai_usage'
    ];
    kpis text[] := ARRAY[
        'active_learners', 'completion_rate', 'attempts', 'passes',
        'paid_subscriptions', 'campaign_deliveries'
    ];
    name text;
    obj record;
    privilege record;
    different boolean;
    kind "char";
BEGIN
    FOREACH name IN ARRAY names LOOP
        SELECT c.relkind INTO kind
        FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'mart' AND c.relname = name;
        IF kind IS DISTINCT FROM 'r' THEN
            RAISE EXCEPTION 'expected mart.% to be a table, found %', name, kind;
        END IF;
        EXECUTE format('LOCK TABLE raw.%I, mart.%I IN ACCESS EXCLUSIVE MODE', name, name);
        EXECUTE format(
            'SELECT EXISTS ((SELECT * FROM raw.%1$I EXCEPT ALL SELECT * FROM mart.%1$I)
                           UNION ALL
                           (SELECT * FROM mart.%1$I EXCEPT ALL SELECT * FROM raw.%1$I))',
            name
        ) INTO different;
        IF different THEN
            RAISE EXCEPTION 'raw.% and mart.% differ; refusing to discard data', name, name;
        END IF;
    END LOOP;

    CREATE TEMP TABLE saved_reporting_objects ON COMMIT DROP AS
    SELECT n.nspname AS schema_name, c.relname AS object_name, c.relkind,
           pg_get_viewdef(c.oid, true) AS definition, c.relacl, c.relowner, c.oid
    FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
    WHERE (n.nspname = 'kpi' AND c.relname = ANY(kpis) AND c.relkind = 'm')
       OR (n.nspname = 'metabase' AND c.relkind = 'v');

    IF (SELECT count(*) FROM saved_reporting_objects WHERE schema_name = 'kpi') <> cardinality(kpis) THEN
        RAISE EXCEPTION 'expected KPI materialized views are missing';
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE ((n.nspname = 'mart' AND c.relname = ANY(names))
            OR c.oid IN (SELECT oid FROM saved_reporting_objects))
          AND (c.relowner <> 'simzy_app'::regrole OR c.reloptions IS NOT NULL
               OR (c.relkind = 'm' AND NOT c.relispopulated)
               OR c.relrowsecurity OR obj_description(c.oid, 'pg_class') IS NOT NULL)
    ) OR EXISTS (
        SELECT 1 FROM pg_attribute a
        WHERE (a.attrelid IN (SELECT oid FROM saved_reporting_objects)
               OR a.attrelid IN (
                   SELECT c.oid FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                   WHERE n.nspname = 'mart' AND c.relname = ANY(names)
               ))
          AND (a.attacl IS NOT NULL OR col_description(a.attrelid, a.attnum) IS NOT NULL)
    ) OR EXISTS (
        SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'mart' AND c.relname = ANY(names) AND c.relacl IS NOT NULL
    ) OR EXISTS (
        SELECT 1 FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'mart' AND c.relname = ANY(names) AND NOT t.tgisinternal
    ) THEN
        RAISE EXCEPTION 'reporting objects have unsupported ownership or customizations';
    END IF;

    IF EXISTS (
        SELECT 1 FROM saved_reporting_objects o,
             LATERAL aclexplode(coalesce(o.relacl, acldefault('r', o.relowner))) a
        WHERE a.grantor <> o.relowner
    ) THEN
        RAISE EXCEPTION 'reporting objects have privileges granted by another role';
    END IF;

    CREATE TEMP TABLE saved_reporting_grants ON COMMIT DROP AS
    SELECT o.schema_name, o.object_name, a.grantee, a.privilege_type, a.is_grantable
    FROM saved_reporting_objects o,
         LATERAL aclexplode(coalesce(o.relacl, acldefault('r', o.relowner))) a
    WHERE a.grantee <> o.relowner;

    CREATE TEMP TABLE saved_kpi_indexes ON COMMIT DROP AS
    SELECT indexdef FROM pg_indexes WHERE schemaname = 'kpi' AND tablename = ANY(kpis);

    FOR obj IN SELECT * FROM saved_reporting_objects WHERE schema_name = 'metabase' LOOP
        EXECUTE format('DROP VIEW %I.%I', obj.schema_name, obj.object_name);
    END LOOP;
    FOR obj IN SELECT * FROM saved_reporting_objects WHERE schema_name = 'kpi' LOOP
        EXECUTE format('DROP MATERIALIZED VIEW %I.%I', obj.schema_name, obj.object_name);
    END LOOP;
    FOREACH name IN ARRAY names LOOP
        EXECUTE format('DROP TABLE mart.%I', name);
        EXECUTE format('CREATE VIEW mart.%1$I AS SELECT * FROM raw.%1$I', name);
    END LOOP;
    FOR obj IN SELECT * FROM saved_reporting_objects WHERE schema_name = 'kpi' LOOP
        EXECUTE format('CREATE MATERIALIZED VIEW %I.%I AS %s', obj.schema_name, obj.object_name, obj.definition);
    END LOOP;
    FOR obj IN SELECT indexdef FROM saved_kpi_indexes LOOP
        EXECUTE obj.indexdef;
    END LOOP;
    FOR obj IN SELECT * FROM saved_reporting_objects WHERE schema_name = 'metabase' LOOP
        EXECUTE format('CREATE VIEW %I.%I AS %s', obj.schema_name, obj.object_name, obj.definition);
    END LOOP;

    FOR obj IN SELECT * FROM saved_reporting_objects LOOP
        FOR privilege IN
            SELECT DISTINCT a.grantee
            FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace,
                 LATERAL aclexplode(coalesce(c.relacl, acldefault('r', c.relowner))) a
            WHERE n.nspname = obj.schema_name AND c.relname = obj.object_name AND a.grantee <> c.relowner
        LOOP
            EXECUTE format(
                'REVOKE ALL ON %I.%I FROM %s', obj.schema_name, obj.object_name,
                CASE WHEN privilege.grantee = 0 THEN 'PUBLIC' ELSE quote_ident(pg_get_userbyid(privilege.grantee)) END
            );
        END LOOP;
        FOR privilege IN
            SELECT * FROM saved_reporting_grants
            WHERE schema_name = obj.schema_name AND object_name = obj.object_name
        LOOP
            EXECUTE format(
                'GRANT %s ON %I.%I TO %s%s', privilege.privilege_type, obj.schema_name, obj.object_name,
                CASE WHEN privilege.grantee = 0 THEN 'PUBLIC' ELSE quote_ident(pg_get_userbyid(privilege.grantee)) END,
                CASE WHEN privilege.is_grantable THEN ' WITH GRANT OPTION' ELSE '' END
            );
        END LOOP;
    END LOOP;
END;
$migration$;

CREATE OR REPLACE FUNCTION app.rebuild_mart()
RETURNS void
LANGUAGE plpgsql
AS $body$
BEGIN
    -- Retained for workers deployed before mart tables became views.
    NULL;
END;
$body$;

COMMIT;
