FROM apache/airflow:2.10.5-python3.12

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY --chown=airflow:root pyproject.toml README.md /opt/simzy/
COPY --chown=airflow:root api /opt/simzy/api
COPY --chown=airflow:root worker /opt/simzy/worker
COPY --chown=airflow:root pipeline /opt/simzy/pipeline
COPY --chown=airflow:root training /opt/simzy/training
COPY --chown=airflow:root metabase /opt/simzy/metabase
COPY --chown=airflow:root shared /opt/simzy/shared
COPY --chown=airflow:root airbyte /opt/simzy/airbyte
COPY --chown=airflow:root dbt /opt/simzy/dbt
COPY --chown=airflow:root airflow/dags /opt/airflow/dags

ENV DBT_PROJECT_DIR=/opt/simzy/dbt

# Keep Airflow on its own SQLAlchemy. The warehouse job uses a separate venv.
RUN python -m venv /opt/simzy-venv \
    && /opt/simzy-venv/bin/pip install --no-cache-dir '/opt/simzy[warehouse]' \
    && chown -R airflow:root /opt/simzy-venv /opt/simzy

USER airflow
