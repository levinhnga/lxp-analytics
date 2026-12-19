from pathlib import Path

import pendulum
from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.timetables.trigger import CronTriggerTimetable

REPO = Path(__file__).resolve().parents[2]
PYTHON = REPO / ".venv" / "bin" / "python"
LOCAL_TZ = pendulum.timezone("Europe/Paris")

with DAG(
    dag_id="lxp_warehouse_batch",
    description="Daily paged pull from LXP into the local warehouse.",
    start_date=pendulum.datetime(2026, 12, 19, tz=LOCAL_TZ),
    schedule=CronTriggerTimetable("0 2 * * *", timezone=LOCAL_TZ),
    catchup=False,
    max_active_runs=1,
    tags=["lxp"],
) as dag:
    BashOperator(
        task_id="worker_batch",
        bash_command=f'"{PYTHON}" -m worker batch',
        cwd=str(REPO),
    )
