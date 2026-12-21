from pathlib import Path

import pendulum
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.timetables.trigger import CronTriggerTimetable

REPO = Path(__file__).resolve().parents[2]
PYTHON = REPO / ".venv" / "bin" / "python"
DOCKER_PYTHON = Path("/opt/simzy-venv/bin/python")
if not PYTHON.exists():
    PYTHON = DOCKER_PYTHON if DOCKER_PYTHON.exists() else Path("python")
LOCAL_TZ = pendulum.timezone("Europe/Paris")

with DAG(
    dag_id="lxp_quality_freshness",
    description="Check warehouse freshness and expire GX history.",
    start_date=pendulum.datetime(2026, 12, 19, tz=LOCAL_TZ),
    schedule=CronTriggerTimetable("0 * * * *", timezone=LOCAL_TZ),
    catchup=False,
    max_active_runs=1,
    tags=["lxp", "quality"],
) as dag:
    BashOperator(
        task_id="check_freshness",
        bash_command=f'"{PYTHON}" -m pipeline.gx.monitor',
        cwd=str(REPO),
    )
