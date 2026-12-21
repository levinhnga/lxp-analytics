-- Run once on existing warehouses before enabling the dbt-backed sync.
BEGIN;
SET LOCAL lock_timeout = '10s';
SET LOCAL ROLE simzy_app;

CREATE OR REPLACE FUNCTION metabase.clear_tenant_views()
RETURNS void
LANGUAGE plpgsql
AS $body$
DECLARE
    old record;
BEGIN
    FOR old IN
        SELECT table_name
        FROM information_schema.views
        WHERE table_schema = 'metabase'
    LOOP
        EXECUTE format('DROP VIEW metabase.%I', old.table_name);
    END LOOP;
END;
$body$;

DO $migration$
DECLARE
    name text;
    kpis text[] := ARRAY[
        'active_learners', 'completion_rate', 'attempts', 'passes',
        'paid_subscriptions', 'campaign_deliveries'
    ];
BEGIN
    PERFORM metabase.clear_tenant_views();

    FOREACH name IN ARRAY kpis LOOP
        EXECUTE format('DROP MATERIALIZED VIEW IF EXISTS kpi.%I', name);
    END LOOP;
END;
$migration$;

CREATE TABLE kpi.active_learners (
    tenant_id uuid NOT NULL,
    active_learners bigint NOT NULL
);
CREATE UNIQUE INDEX active_learners_tenant_idx ON kpi.active_learners (tenant_id);

CREATE TABLE kpi.completion_rate (
    tenant_id uuid NOT NULL,
    enrollments bigint NOT NULL,
    completions bigint NOT NULL,
    completion_rate numeric NOT NULL
);
CREATE UNIQUE INDEX completion_rate_tenant_idx ON kpi.completion_rate (tenant_id);

CREATE TABLE kpi.attempts (
    tenant_id uuid NOT NULL,
    attempts bigint NOT NULL
);
CREATE UNIQUE INDEX attempts_tenant_idx ON kpi.attempts (tenant_id);

CREATE TABLE kpi.passes (
    tenant_id uuid NOT NULL,
    passes bigint NOT NULL
);
CREATE UNIQUE INDEX passes_tenant_idx ON kpi.passes (tenant_id);

CREATE TABLE kpi.paid_subscriptions (
    tenant_id uuid NOT NULL,
    paid_subscriptions bigint NOT NULL
);
CREATE UNIQUE INDEX paid_subscriptions_tenant_idx ON kpi.paid_subscriptions (tenant_id);

CREATE TABLE kpi.campaign_deliveries (
    tenant_id uuid NOT NULL,
    deliveries bigint NOT NULL
);
CREATE UNIQUE INDEX campaign_deliveries_tenant_idx ON kpi.campaign_deliveries (tenant_id);

DROP FUNCTION IF EXISTS app.refresh_kpis();

COMMIT;
