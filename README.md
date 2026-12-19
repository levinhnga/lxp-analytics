# Simzy data platform

Two local FastAPI services share one PostgreSQL database on this machine. Commerce stays in LXP. The new processes do not call a paid API and do not need a cloud account.

- Analytics service, port 8091: datasets, CSV export, and webhooks.
- AI service, port 8092: operator questions through PydanticAI and Ollama at `http://127.0.0.1:11434`, model `qwen2.5`.
- Worker: reads the LXP SQL Server database with a read-only login, writes Parquet on disk, and upserts PostgreSQL.
- Valkey is the job queue. Prometheus and Grafana OSS scrape the services. Metabase Open Source reads tenant views.
- `scripts/up.sh` starts those programs on this machine. PostgreSQL data lives in `~/.simzy-data`. Stop them with `bash scripts/down.sh`.

Card numbers, tokens, OTPs, chat bodies, CV bodies, prompt text, and submission source never leave LXP.

## First run

```sh
bash scripts/bootstrap_host.sh
```

That creates `~/.simzy-data/secrets.env` with mode 600. Set `LXP_SQL_CONNECTION` there to the read-only SQL Server login. Apply `lxp-api/LXP/sql/add_outbox_messages_20261219.sql` before the LXP app writes judge results or course completions.

```sh
cd lxp-analytics
bash scripts/up.sh
python3.12 -m venv .venv
.venv/bin/pip install -e .
set -a && . ~/.simzy-data/secrets.env && set +a
.venv/bin/python -m simzy_data.worker batch
.venv/bin/python -m simzy_data.analytics
.venv/bin/python -m simzy_data.ai
.venv/bin/python -m simzy_data.worker serve
```

The analytics and AI processes listen on 127.0.0.1. Copy the master-tenant API key from the secret file into the backoffice `analyticsApiKey` setting. The country report calls `/v1/datasets/learners-by-country` when that key is set, and uses the LXP report when it is not.

Ollama is separate. Install the local program, then `ollama pull qwen2.5`. The AI service refuses any model endpoint that is not localhost.

```sh
.venv/bin/python -m simzy_data.metabase.setup
```

Metabase is the open-source jar. It has no SMTP server and no external model key. Its login can read only the views in schema `metabase`. Stop the local programs with `bash scripts/down.sh`.

## Phase 4, still on this machine

- `python -m simzy_data.phase4.train` writes a scikit-learn model only after the activity mart has at least 50 labeled rows and both classes. Otherwise it exits without a model.
- `pgvector` is installed on the same PostgreSQL instance. `mart.document_embedding` stays empty until document search is needed.
- dbt Core files are in `dbt/`. They write schema `dbt_kpi` and are not scheduled. Copy `profiles.yml.example` to `~/.dbt/profiles.yml`. Do not create a dbt Cloud account.
- `bash scripts/airbyte_community.sh` stops while LXP is the only source. It does not open an Airbyte Cloud workspace.
- Langfuse is optional and is not started by `scripts/up.sh`. Do not create a Langfuse Cloud project.
- Webhooks are registered on the analytics service at `/v1/webhooks`.
# lxp-analytics
