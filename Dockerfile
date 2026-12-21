FROM python:3.12-slim AS runtime

WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq5 \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY api api
COPY worker worker
COPY pipeline pipeline
COPY training training
COPY metabase metabase
COPY shared shared
COPY airbyte airbyte

RUN pip install --no-cache-dir .

ENV BIND_HOST=0.0.0.0
ENV PYTHONUNBUFFERED=1

FROM runtime AS warehouse
COPY dbt dbt
RUN pip install --no-cache-dir '.[warehouse]'

FROM runtime AS default
