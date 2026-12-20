from __future__ import annotations

from datetime import datetime, timezone

import psycopg

from pipeline.extract import connect_lxp, extract_pages
from pipeline.load import copy_records, finish_load, truncate_staging
from pipeline.parquet_store import export_raw_parquet
from pipeline.sources import INCREMENTAL_TABLES, SOURCES
from pipeline.sqlserver import encode_cursor
from pipeline.tables import TABLES_BY_NAME
from pipeline.transform import transform_source


def crawl(settings) -> list[str]:
    extracted_at = datetime.now(timezone.utc)
    lxp = connect_lxp(settings.lxp_sql_connection)
    try:
        with psycopg.connect(settings.postgres_dsn) as warehouse:
            tenants = _load(warehouse, lxp, settings, extracted_at)
            export_raw_parquet(warehouse, settings.parquet_dir, settings.extract_page_size)
            return tenants
    finally:
        lxp.close()


def _load(warehouse, lxp, settings, extracted_at) -> list[str]:
    ensure_cursors(warehouse)
    warehouse.commit()
    cursors = read_cursors(warehouse)
    next_cursors = dict(cursors)
    loaded: set[str] = set()
    with warehouse.transaction():
        truncate_staging(warehouse)
        for source in SOURCES:
            after = cursors.get(source.name) if source.incremental else None
            spec = TABLES_BY_NAME[source.table]
            for page in extract_pages(lxp, source.name, settings.extract_page_size, after, settings.lxp_identity_tables):
                records = transform_source(source.name, page, extracted_at)
                if records:
                    copy_records(warehouse, spec, records)
                    loaded.add(source.table)
                if source.incremental:
                    next_cursors[source.name] = encode_cursor(source.keys, page[-1])
        finish_load(warehouse, loaded, INCREMENTAL_TABLES)
        write_cursors(warehouse, next_cursors)
    return [str(row[0]) for row in warehouse.execute("SELECT tenant_id FROM raw.tenants")]


def ensure_cursors(connection) -> None:
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS app.extract_cursor (
            source text PRIMARY KEY,
            last_key text NOT NULL DEFAULT ''
        )
        """
    )


def read_cursors(connection) -> dict[str, str]:
    rows = connection.execute("SELECT source, last_key FROM app.extract_cursor").fetchall()
    return {str(source): str(last_key) for source, last_key in rows if last_key}


def write_cursors(connection, cursors: dict[str, str]) -> None:
    for source, last_key in cursors.items():
        if not last_key:
            continue
        connection.execute(
            """
            INSERT INTO app.extract_cursor (source, last_key)
            VALUES (%s, %s)
            ON CONFLICT (source) DO UPDATE SET last_key = EXCLUDED.last_key
            """,
            (source, last_key),
        )
