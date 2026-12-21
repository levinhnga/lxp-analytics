# Simzy data platform

Local FastAPI services share one PostgreSQL database on this machine. Commerce stays in LXP. The new processes do not call a paid API and do not need a cloud account.

- Analytics Gateway, port 8094: validates LXP login tokens, checks user access in LXP SQL Server, and routes requests to Analytics or Intelligent.
- Analytics service, port 8091: datasets, CSV export, prompt usage, campaign deliveries, and webhooks.
- Intelligent service, port 8092: operator questions through PydanticAI and Ollama at `http://ollama:11434`, model `qwen2.5:3b`. It also serves `/v1/predict` and `/v1/documents/search`.
- Airbyte copies the allowed LXP columns into schema `landing`. The warehouse job loads `raw` and builds the KPI tables. Most `mart` objects are views of `raw`; `mart.document_embedding` remains a table.
- Valkey is the job queue. Prometheus and Grafana OSS scrape the services. Loki collects container logs. Metabase Open Source reads tenant views.
- `scripts/docker/up.sh` starts the platform in Docker and installs local Airbyte. PostgreSQL data lives in `~/.lxp-analytics/docker`. Stop and remove the Compose containers, including orphaned services, with `bash scripts/docker/down.sh`; persistent data and Airbyte are retained.

Card numbers, tokens, OTPs, chat bodies, CV bodies, prompt text, and submission source never leave LXP.

## Analytics and dbt use cases

For an inventory of implemented capabilities and proposed follow-up features, see [analytics documentation](docs/README.md).

The warehouse is PostgreSQL `simzy_data`. Airbyte copies selected LXP data to `landing`; GX checks it before Python loads `staging` and `raw`. The `mart` views expose the loaded data, and dbt builds six per-tenant KPI tables from those views. The scheduled job then writes rule-based insights and marks the batch ready. Results are warehouse snapshots, not live LXP queries. The scheduled sync runs daily at 02:00 Europe/Paris when the Airflow DAG is unpaused.

### Analytics datasets

The Analytics service provides these tenant-scoped datasets at `GET /v1/datasets/{dataset}`. Each also has a CSV endpoint at `GET /v1/datasets/{dataset}/export`.

| Dataset | Use case and current behavior |
| --- | --- |
| `learners-by-country` | Count active, non-deleted, non-anonymous users by region and country. Optional `referenceDate` restricts users to those whose last login is at or after that date. |
| `learning-activity` | Inspect activity records, including user, course, lesson, timestamp, pass status and runtime. Optional `referenceDate` filters activity timestamps from that date onward. |
| `subscriptions` | Review subscription records, packages, paid/active status, start and end dates, and cancellation dates. |
| `campaign-deliveries` | Review campaign delivery records and their sent, opened and clicked timestamps. |
| `prompt-usage` | Count prompt-log requests by prompt section; prompt text is not included. |

Learning activity, subscriptions and campaign deliveries support `limit` and `offset`: the API bounds each page to 1–1,000 rows. Their CSV exports start at the first row and are limited to 100,000 rows. Country and prompt-usage results are aggregated rather than paginated. All five datasets query `mart` directly; they are not dbt KPI models.

The gateway exposes the dataset and export routes on port 8094 and authenticates the LXP user and tenant. The Analytics service also exposes them on its internal port 8091. The backoffice currently uses the gateway for country reports, prompt usage and campaign deliveries.

### dbt KPI models

`dbt build` materializes the following tables in the `kpi` schema, with at most one row per tenant in each table. Counts cover the available warehouse data unless a time window is stated.

| Model | Use case | Definition |
| --- | --- | --- |
| `kpi.active_learners` | Measure recent learner engagement. | Distinct users with an eligible login or learning activity on or after the 30-day threshold at build time. Login records require active, non-deleted, non-anonymous users; the activity branch does not apply those user-status filters. There is no upper timestamp bound. |
| `kpi.completion_rate` | Track course completion against enrollments. | Distinct tenant/user/course enrollment pairs; a pair is complete if at least one matching completion exists. The rate is completed pairs divided by enrolled pairs, rounded to four decimal places. Completions without an enrollment are excluded. |
| `kpi.attempts` | Measure recorded learning activity volume. | Count of all rows in `mart.learning_activity`, including attempts, submissions and interviews; it is not limited to one activity type. |
| `kpi.passes` | Measure successful recorded activity. | Count of `mart.learning_activity` rows where `passed` is true. |
| `kpi.paid_subscriptions` | Track current paid subscriptions. | Count paid and active subscription records that are not cancelled and have no end date or an end date at or after build time. This counts records, not distinct users; start date is not checked. |
| `kpi.campaign_deliveries` | Track sent campaign delivery volume. | Count delivery records with a non-null `sent_at`; this is not an open or click count. |

A model can have no row for a tenant with no qualifying data; absence is not automatically a zero. The models are tables refreshed by dbt, so time-based results reflect the build time. They are available through tenant-specific Metabase views and to the Intelligent service's named-dataset reader; there is no dedicated KPI REST route in the Analytics service.

dbt checks that each model's `tenant_id` is non-null and unique. Its business-rule test checks nonnegative counts, completions no greater than enrollments, and completion rates between 0 and 1. dbt also refreshes tenant-scoped Metabase views around its build. GX instead checks incoming landing data; it does not replace these dbt tests.

### Other implemented analytics capabilities

- **Metabase dashboards:** setup creates dashboard cards for users by country, prompt usage and campaign deliveries when matching tenant views exist. The six KPI views and other dataset views are also available for building reports. Metabase reads the `metabase` schema; dashboard access must be managed separately.
- **Ask analytics:** `POST /v1/ask` uses the local Intelligent service and its allowlisted tenant-scoped datasets, including the six dbt KPIs, selected mart data and insights. An overall active-learners-today question uses a separate current UTC-day query, not the 30-day dbt model. It reports the last successful sync time and refuses a daily count when the snapshot predates that day. Answers are not live.
- **Suggested insights:** Python writes `kpi.insight` after dbt, not as a dbt model. It flags learners with no activity for the configured period (`INACTIVITY_DAYS`, default 14), completion below the configured cutoff (`COMPLETION_CUTOFF`, default 0.4), and paid active subscriptions ending within the configured period (`SUBSCRIPTION_ENDING_DAYS`, default 7). These are suggestions; applying an audience remains in LXP.
- **Refresh webhooks:** the Analytics service supports listing, registering and deleting tenant webhooks under `/v1/webhooks`. After a successful batch it attempts to send a signed `dataset.refreshed` event when configured. Delivery is best-effort; these webhook routes are not exposed by the gateway.
- **Activity prediction:** `POST /v1/predict` estimates whether an activity will pass from its kind and runtime using a local trained model. Training requires at least 50 labeled activity rows and both pass/fail classes; without a model, prediction is unavailable.
- **Document search:** `POST /v1/documents/search` searches tenant document embeddings using a supplied vector, or lists document IDs when no vector is supplied. Results depend on documents having been indexed.

Ask analytics also has tenant-scoped summaries for questions such as:

- How many non-deleted courses are active, and how many were created in the last 30 days?
- Which courses have the most enrolled learners, and how many of those learners completed them?
- Which countries have the most active, non-deleted, non-anonymous users?
- How many learning activity records and passes are there, and how many activity records occurred in the last 30 days?
- How many campaign delivery records have sent, opened and clicked timestamps?

The course ranking returns at most 50 non-deleted courses, ordered by distinct enrolled learners; completion counts use matching enrolled user/course pairs. Country results are also limited to 50 rows. Activity and campaign totals cover available warehouse records, not just the current day. The 30-day windows end at query time and exclude future timestamps. Every new summary includes the last successful batch time; if no batch has completed, it reports the data as unavailable. Answers remain subject to model interpretation and are not live.

Course creation dates require the additional LXP field `Courses.CreatedDate`. The 30-day course count is unavailable while any non-deleted course in the snapshot has a missing creation date. For an existing installation, coordinate this rollout before enabling the updated loader:

1. Pause the warehouse DAG and any other batch triggers, and back up the warehouse.
2. Apply the one-time [course creation date migration](sql/05-course-created-at.sql):
   ```sh
   docker exec -i simzy-analytics-postgres-1 psql -U simzy -d simzy_data -v ON_ERROR_STOP=1 < sql/05-course-created-at.sql
   ```
3. In the existing Airbyte connection, select `CreatedDate` for the `Courses` stream while retaining exactly the other approved selections in [airbyte/streams.py](airbyte/streams.py). The sync rejects a connection that does not match the approved field list.
4. Rebuild and recreate the Airflow, worker and Intelligent images. Trigger a successful warehouse sync to populate creation dates, verify the summaries, and resume the DAG.

The migration adds nullable columns; existing course rows remain without creation dates until a successful updated sync. Do not select additional sensitive fields in Airbyte. The new source field and summaries are not active in an existing deployment until this rollout is complete.

## Layout

- `api/analytics`, `api/intelligent`, and `api/gateway`: HTTP services, each with presentation, application, domain, and infrastructure. The gateway's `bootstrap.py` wires its implementations to application ports.
- `api/intelligent/infrastructure/ollama/`: local model prompt, agent setup, and snapshot-aware answer handling.
- `worker/`: batch and queue process.
- `pipeline/`: extract, transform, and load from LXP into PostgreSQL.
- `training/`, `metabase/`, `shared/`: model training, dashboard setup, and helpers used by more than one process. Shared helpers are grouped into `shared/config/`, `shared/database/`, and `shared/http/`; cross-cutting metrics remain in `shared/metrics.py`.
- `sql/`, `dbt/`, `scripts/`, `observability/`: database, transforms, host scripts, and monitoring. Shell scripts live under `scripts/host`, `scripts/sql`, `scripts/airflow`, and `scripts/airbyte`.
- `tests/`: tests grouped by source component and subfolder, for example `tests/pipeline/gx`, `tests/airflow/dags`, and `tests/scripts/docker`.

## First run

```sh
bash scripts/host/bootstrap_host.sh
```

That creates `~/.lxp-analytics/secrets.env` with mode 600. Set `LXP_SQL_CONNECTION` there to the read-only SQL Server login. Quote its value because the startup script reads the file as shell syntax. Docker Desktop must be running.

In the private file set `LXP_JWT_ISSUER` and `LXP_JWT_KEY` to the issuer and signing key used by the LXP API that authenticates the backoffice. Treat the key as highly sensitive: it can also sign tokens. Set `LXP_GATEWAY_SQL_CONNECTION` to a dedicated SQL Server login with only SELECT on `dbo.AspNetUsers`, `dbo.AspNetUserRoles`, and `dbo.AspNetRoles`; quote connection strings for shell syntax. The gateway requires encrypted SQL connections with certificate and hostname validation. If using a database with `AppUsers`, `AppUserRoles`, and `AppRoles` instead, set `LXP_IDENTITY_TABLES=app` and grant SELECT on those tables. This setting also selects the users table for ingestion. Set `GATEWAY_ALLOWED_ORIGINS` to a comma-separated list of trusted backoffice origins when they differ from localhost:4200. Never use `*`.

```sh
LXP_JWT_ISSUER='<LXP token issuer>'
LXP_JWT_KEY='<LXP token signing key>'
LXP_GATEWAY_SQL_CONNECTION='<read-only SQL Server connection string>'
```

```sh
cd lxp-analytics
bash scripts/docker/up.sh
```

Airflow listens on `http://127.0.0.1:8080` and schedules `python -m airbyte sync` every day at 02:00 Europe/Paris when the `lxp_warehouse_batch` DAG is unpaused. Airbyte writes the allowed LXP columns into schema `landing`. The sync loads the warehouse, runs dbt to build and test the KPI tables in schema `kpi`, refreshes the tenant-scoped Metabase views, and writes Parquet. Empty KPI tables are present at first boot so readers can connect before the first sync. The sync needs `LXP_SQL_CONNECTION` before it can copy data. Airbyte listens on `http://127.0.0.1:8000`.

Before loading `staging` and `raw`, Great Expectations Core validates landing data using the rules in `pipeline/gx/`. Missing tables or selected columns, null IDs, and duplicate IDs fail the sync. Type mismatches, missing tenant or required values, enrollment references outside the same tenant, negative prices or runtimes, and reversed subscription or submission date ranges are warnings. Empty streams are allowed. The existing Python transforms may still reject invalid values even when GX only warns. dbt separately tests KPI uniqueness, nonnegative counts, completion counts, and rates.

GX also warns when a stream's row count changes by more than 50% from the previous successful batch; when the previous count is zero, any nonzero count warns. The first successful batch establishes the baseline. When unpaused, the hourly Airflow DAG `lxp_quality_freshness` fails if the last successful batch is missing, in the future, or over 36 hours old. These alerts appear in Airflow and its logs; no external notification is configured.

For existing warehouses, back up the database and apply the one-time GX history migration before deploying the updated Airflow and worker images:

```sh
docker exec -i simzy-analytics-postgres-1 psql -U simzy -d simzy_data -v ON_ERROR_STOP=1 < sql/04-gx-quality.sql
```

GX runs locally with analytics disabled. It saves aggregate good/bad counts and rule counts for each stream, plus at most 1,000 record-ID samples per run, in private PostgreSQL tables. Samples contain only the source ID, stream, and failed rules; an empty `failed_rules` array means the sampled record passed. The sample reserves up to 500 places each for good and bad records, then fills unused places from the other group; it is not a statistical sample. Logs do not contain source IDs. History is removed after 30 days by the hourly freshness task or the next validation run; if both stop, cleanup resumes when either runs again. Access requires an authorized warehouse operator, not the tenant-scoped Metabase reader.

```sql
SELECT r.observed_at, r.completed_at, r.outcome, r.failure_reason, s.stream,
       s.row_count, s.previous_count, s.good_count, s.bad_count, s.rule_counts, s.warnings
FROM app.data_quality_runs r
LEFT JOIN app.data_quality_streams s USING (run_id)
ORDER BY r.observed_at DESC, s.stream;

SELECT r.observed_at, s.stream, s.source_id, s.failed_rules
FROM app.data_quality_runs r
JOIN app.data_quality_samples s USING (run_id)
ORDER BY r.observed_at DESC, s.stream;
```

Rebuild and recreate both the Airflow and worker services to enable the updated checks. The migration is already included for fresh warehouses.

For an existing Docker warehouse created before `mart` used views, back up the database and apply the one-time migration:

```sh
docker exec -i simzy-analytics-postgres-1 psql -U simzy -d simzy_data -v ON_ERROR_STOP=1 < sql/02-mart-views.sql
```

The migration stops if existing `raw` and `mart` data differ or reporting objects have unsupported customizations.

Before deploying the dbt-backed KPI build to an existing warehouse, apply the one-time KPI migration (after `02-mart-views.sql` if that migration is needed):

```sh
docker exec -i simzy-analytics-postgres-1 psql -U simzy -d simzy_data -v ON_ERROR_STOP=1 < sql/03-dbt-kpis.sql
```

This replaces the old SQL materialized KPI views with empty tables; trigger `lxp_warehouse_batch` once in Airflow after deploying so dbt populates the KPI tables and recreates the tenant-scoped Metabase views. Back up the database before applying it.

The backoffice uses `analyticsGatewayUrl` for country reports, prompt usage, campaign deliveries, and `Ask analytics`. Configure it to the gateway's HTTPS address in deployed environments; an empty URL retains the existing LXP report fallback. The gateway validates each bearer token locally and queries the LXP database for an active `SUPER_ADMIN`, `ADMIN`, or `MANAGER` account with a nonempty tenant; it rejects a different selected tenant. Configure an `ANALYTICS_API_KEYS` entry for each permitted tenant in the private secret file. Keys stay server-side; do not put them in the Angular environment. Users without an assigned tenant are denied.

Ask analytics allows up to five minutes for the local AI service. Loading the model and generating an answer can take several minutes on CPU; a gateway timeout returns HTTP 504.

For a question such as “How many active learners are there today?”, the answer counts distinct users who logged in or had learning activity during the current UTC calendar day, using the warehouse snapshot. It reports when the last sync completed and does not report a daily count when that sync predates the day. The existing active-learners KPI covers the last 30 days.

Compose exposes the gateway and internal services only on localhost. For remote use, publish the gateway behind HTTPS and keep Analytics and Intelligent private; configure LXP and the gateway on trusted networks. No gateway-specific LXP API endpoint is required. Outside Compose, set `INTELLIGENT_URL` to the Intelligent service address; the legacy `AI_URL` is used only when `INTELLIGENT_URL` is unset.

Ollama runs in Docker and keeps the model files in `~/.ollama`. The start script pulls `qwen2.5:3b` if it is missing. The Intelligent service refuses any model endpoint that is not local.

On macOS, the same model can run natively with Metal acceleration instead of Docker's CPU-only inference. Install native Ollama and `qwen2.5:3b`, then run `sh scripts/docker/enable-native-ollama.sh`. This installs a login service listening only on `127.0.0.1:11435` and enables it for subsequent Docker starts. Recreate the Intelligent service to apply it to an existing stack. To switch back, stop the `io.simzy.analytics.ollama-metal` launch agent, remove its plist and `~/.lxp-analytics/native-ollama.enabled`, then recreate Intelligent using the default Docker configuration. Review `scripts/docker/up.sh` before running it: it can stop existing local services and recreate its build directory.

Metabase runs in Docker at `http://127.0.0.1:3000`. The start script creates the admin login and points Metabase at host `postgres`. Its login can read only the views in schema `metabase`. Open Grafana at `http://127.0.0.1:3001` for service health, request charts, and live logs. Stop the Compose services with `bash scripts/docker/down.sh`.

## Additional local capabilities

- `python -m training` writes a scikit-learn model only after the activity mart has at least 50 labeled rows and both classes. Otherwise it exits without a model. `/v1/predict` reads that file when it exists.
- `pgvector` is installed on the same PostgreSQL instance. `python -m pipeline` leaves `mart.document_embedding` unchanged until documents are indexed. `/v1/documents/search` reads that table.
- dbt Core models in `dbt/` are the source of truth for the six KPI tables in schema `kpi`; the scheduled Airbyte sync runs `dbt build` after loading `raw` and `mart`. For a manual build, run `uv sync --extra warehouse`, export `ANALYTICS_DB_PASSWORD` from the local secrets file, then run `uv run --extra warehouse dbt build --project-dir dbt --profiles-dir dbt`. The profile defaults to `127.0.0.1:5433`; set `DBT_HOST` and `DBT_PORT` when connecting from another environment. The sync uses `DBT_PROJECT_DIR` if set; the Airflow image sets it to `/opt/simzy/dbt`. No dbt Cloud account is needed.
- `bash scripts/airbyte/install.sh` installs local Airbyte with `abctl`. It does not open an Airbyte Cloud workspace.
- Webhooks are registered on the analytics service at `/v1/webhooks`.
