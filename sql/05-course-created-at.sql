-- Apply once to an existing warehouse as its owner, before deploying the updated loader.
BEGIN;
SET LOCAL lock_timeout = '10s';
SET LOCAL ROLE simzy_app;

ALTER TABLE raw.courses ADD COLUMN created_at timestamptz;
ALTER TABLE staging.courses ADD COLUMN created_at timestamptz;
CREATE OR REPLACE VIEW mart.courses AS SELECT * FROM raw.courses;

COMMIT;
