-- Apply once to an existing warehouse as its owner.
BEGIN;
SET LOCAL ROLE simzy_app;

CREATE TABLE app.data_quality_runs (
    run_id uuid PRIMARY KEY,
    observed_at timestamptz NOT NULL DEFAULT now(),
    outcome text NOT NULL CHECK (outcome IN ('failed', 'validated', 'succeeded')),
    failure_reason text,
    completed_at timestamptz,
    CHECK ((outcome = 'succeeded') = (completed_at IS NOT NULL))
);
CREATE INDEX data_quality_runs_observed_idx ON app.data_quality_runs (observed_at);
CREATE INDEX data_quality_runs_completed_idx ON app.data_quality_runs (completed_at DESC)
    WHERE outcome = 'succeeded';

CREATE TABLE app.data_quality_streams (
    run_id uuid NOT NULL REFERENCES app.data_quality_runs(run_id) ON DELETE CASCADE,
    stream text NOT NULL,
    row_count bigint NOT NULL CHECK (row_count >= 0),
    previous_count bigint CHECK (previous_count >= 0),
    good_count bigint NOT NULL CHECK (good_count >= 0),
    bad_count bigint NOT NULL CHECK (bad_count >= 0),
    rule_counts jsonb NOT NULL,
    warnings jsonb NOT NULL,
    PRIMARY KEY (run_id, stream),
    CHECK (good_count + bad_count = row_count)
);

CREATE TABLE app.data_quality_samples (
    run_id uuid NOT NULL REFERENCES app.data_quality_runs(run_id) ON DELETE CASCADE,
    stream text NOT NULL,
    source_id text,
    failed_rules text[] NOT NULL
);
CREATE INDEX data_quality_samples_run_idx ON app.data_quality_samples (run_id);

COMMIT;
