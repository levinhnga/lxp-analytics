# Simzy data platform

Two local FastAPI services share one PostgreSQL database on this machine. Commerce stays in LXP. The new processes do not call a paid API and do not need a cloud account.

- Analytics service, port 8091: datasets, CSV export, prompt usage, campaign deliveries, and webhooks.
- AI service, port 8092: operator questions through PydanticAI and Ollama at `http://127.0.0.1:11434`, model `qwen2.5:3b`. It also serves `/v1/predict` and `/v1/documents/search`.
- Worker: reads the LXP SQL Server database with a read-only login, writes Parquet on disk, and upserts PostgreSQL.
- Valkey is the job queue. Prometheus and Grafana OSS scrape the services. Loki and Promtail collect the local log files into Grafana. Metabase Open Source reads tenant views.
- `scripts/host/up.sh` starts those programs on this machine. PostgreSQL data lives in `~/.lxp-analytics`. Stop them with `bash scripts/host/down.sh`.

Card numbers, tokens, OTPs, chat bodies, CV bodies, prompt text, and submission source never leave LXP.

## Layout

- `api/analytics` and `api/ai`: HTTP services, each with presentation, application, domain, and infrastructure.
- `worker/`: batch and queue process.
- `pipeline/`: extract, transform, and load from LXP into PostgreSQL.
- `training/`, `metabase/`, `shared/`: model training, dashboard setup, and settings or HTTP helpers used by more than one process.
- `sql/`, `dbt/`, `scripts/`, `observability/`: database, transforms, host scripts, and monitoring. Shell scripts live under `scripts/host`, `scripts/sql`, `scripts/airflow`, and `scripts/airbyte`.
- `tests/`: one test file per module, in folders that match the code (`tests/api`, `tests/airflow`, `tests/dbt`, `tests/worker`, `tests/pipeline`).

## First run

```sh
bash scripts/host/bootstrap_host.sh
```

That creates `~/.lxp-analytics/secrets.env` with mode 600. Set `LXP_SQL_CONNECTION` there to the read-only SQL Server login. The worker crawls LXP tables directly. Python dependencies are installed with `uv`.

```sh
cd lxp-analytics
bash scripts/host/up.sh
bash scripts/host/sync.sh
set -a && . ~/.lxp-analytics/secrets.env && set +a
.venv/bin/python -m api.analytics
.venv/bin/python -m api.ai
.venv/bin/python -m worker serve
bash scripts/airflow/airflow_up.sh
```

Airflow listens on `http://127.0.0.1:8080` and runs `python -m worker batch` every day at 02:00 Europe/Paris. The DAG is `lxp_warehouse_batch`. The batch reads LXP in pages of 5000 rows, copies each page into PostgreSQL, and writes Parquet from the warehouse. Learning activity is incremental after the first crawl. Dimension tables are still a full paged snapshot so updates and deletes stay visible. `worker serve` stays a long-running process and is not an Airflow task. The batch still needs `LXP_SQL_CONNECTION` before it can copy data.

The analytics and AI processes listen on 127.0.0.1. Copy the master-tenant API key from the secret file into the backoffice `analyticsApiKey` setting. The country report, prompt usage report, and marketing dashboard call the analytics service when that key is set, and use LXP when it is not. Backoffice `Ask analytics` calls `/v1/ask`.

Ollama is separate. Install the local program, then `ollama pull qwen2.5:3b`. The AI service refuses any model endpoint that is not localhost.

```sh
.venv/bin/python -m metabase
```

Metabase is the open-source jar. It has no SMTP server and no external model key. Its login can read only the views in schema `metabase`. Open Grafana at `http://127.0.0.1:3001` for service health, request charts, and live logs. Stop the local programs with `bash scripts/host/down.sh`.

## Optional pieces, still on this machine

- `python -m training` writes a scikit-learn model only after the activity mart has at least 50 labeled rows and both classes. Otherwise it exits without a model. `/v1/predict` reads that file when it exists.
- `pgvector` is installed on the same PostgreSQL instance. `python -m pipeline` leaves `mart.document_embedding` unchanged until documents are indexed. `/v1/documents/search` reads that table.
- dbt Core files are in `dbt/`. They write schema `dbt_kpi` for the same KPI set as the SQL views and are not scheduled. Copy `profiles.yml.example` to `~/.dbt/profiles.yml`. Do not create a dbt Cloud account.
- `bash scripts/airbyte/airbyte_community.sh` stops while LXP is the only source. It does not open an Airbyte Cloud workspace.
- Webhooks are registered on the analytics service at `/v1/webhooks`.
# lxp-analytics
