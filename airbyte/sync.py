from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from airbyte.client import ensure_connection, run_sync
from pipeline.landing import load_from_landing
from pipeline.load import mark_batch_ready
from shared.metrics import LOADS
from worker.notify import notify_refresh


def sync_warehouse(settings, resume_job_id: int | None = None) -> list[str]:
    if not settings.postgres_dsn:
        raise RuntimeError("POSTGRES_DSN is not set")
    connection_id = ensure_connection(settings)
    run_sync(settings, connection_id, resume_job_id)
    tenants, quality_run_id = load_from_landing(settings)
    _build_kpis()
    _write_insights(settings)
    with _warehouse_connection(settings.postgres_dsn) as warehouse:
        from pipeline.gx.history import mark_succeeded

        mark_succeeded(warehouse, quality_run_id)
        mark_batch_ready(warehouse)
    LOADS.labels("batch").inc()
    notify_refresh(settings, tenants)
    return tenants


def _warehouse_connection(dsn: str):
    import psycopg

    return psycopg.connect(dsn)


def _build_kpis() -> None:
    project_dir = Path(os.environ.get("DBT_PROJECT_DIR", str(Path(__file__).resolve().parents[1] / "dbt")))
    if not (project_dir / "dbt_project.yml").is_file():
        raise RuntimeError(f"dbt project not found: {project_dir}")
    dbt = Path(sys.executable).with_name("dbt")
    subprocess.run(
        [
            str(dbt),
            "build",
            "--project-dir",
            str(project_dir),
            "--profiles-dir",
            str(project_dir),
        ],
        check=True,
    )


def _write_insights(settings) -> None:
    import psycopg

    from worker.insights import write_insights

    with psycopg.connect(settings.postgres_dsn) as connection:
        write_insights(
            connection,
            settings.completion_cutoff,
            settings.inactivity_days,
            settings.subscription_ending_days,
        )
