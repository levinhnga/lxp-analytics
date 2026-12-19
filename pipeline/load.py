from __future__ import annotations

from psycopg import sql

from pipeline.sources import INCREMENTAL_TABLES
from pipeline.tables import TABLES, TableSpec


def load_frames(connection, frames: dict[str, list[dict]]) -> None:
    with connection.transaction():
        truncate_staging(connection)
        loaded = set()
        for spec in TABLES:
            records = frames.get(spec.name) or []
            if records:
                copy_records(connection, spec, records)
                loaded.add(spec.name)
        finish_load(connection, loaded, frozenset())


def truncate_staging(connection) -> None:
    for spec in TABLES:
        connection.execute(
            sql.SQL("TRUNCATE TABLE {}.{}").format(sql.Identifier("staging"), sql.Identifier(spec.name))
        )


def copy_records(connection, spec: TableSpec, records: list[dict]) -> None:
    if records:
        _copy(connection, "staging", spec, records)


def finish_load(connection, loaded: set[str], incremental: frozenset[str] = INCREMENTAL_TABLES) -> None:
    connection.execute("SELECT app.assert_tenant_isolation()")
    for spec in TABLES:
        if spec.name not in loaded:
            continue
        if spec.name not in incremental:
            _delete_missing(connection, spec)
        _upsert(connection, spec)
    connection.execute("SELECT app.rebuild_mart()")
    connection.execute("SELECT app.refresh_kpis()")
    connection.execute("SELECT metabase.refresh_tenant_views()")
    connection.execute(
        "UPDATE app.load_state SET batch_ready = true, last_batch_at = now() WHERE id = 1"
    )


def _copy(connection, schema: str, spec: TableSpec, records: list[dict]) -> None:
    statement = sql.SQL("COPY {}.{} ({}) FROM STDIN").format(
        sql.Identifier(schema),
        sql.Identifier(spec.name),
        sql.SQL(", ").join(sql.Identifier(column) for column in spec.columns),
    )
    with connection.cursor() as cursor:
        with cursor.copy(statement) as copy:
            for record in records:
                copy.write_row([record[column] for column in spec.columns])


def _delete_missing(connection, spec: TableSpec) -> None:
    key = spec.key[0]
    connection.execute(
        sql.SQL(
            "DELETE FROM {}.{} AS target WHERE NOT EXISTS ("
            "SELECT 1 FROM {}.{} AS source WHERE source.{} = target.{})"
        ).format(
            sql.Identifier("raw"),
            sql.Identifier(spec.name),
            sql.Identifier("staging"),
            sql.Identifier(spec.name),
            sql.Identifier(key),
            sql.Identifier(key),
        )
    )


def _upsert(connection, spec: TableSpec) -> None:
    key = spec.key[0]
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = EXCLUDED.{}").format(sql.Identifier(column), sql.Identifier(column))
        for column in spec.columns
        if column != key
    )
    connection.execute(
        sql.SQL(
            "INSERT INTO {}.{} ({}) SELECT {} FROM {}.{} ON CONFLICT ({}) DO UPDATE SET {}"
        ).format(
            sql.Identifier("raw"),
            sql.Identifier(spec.name),
            sql.SQL(", ").join(sql.Identifier(column) for column in spec.columns),
            sql.SQL(", ").join(sql.Identifier(column) for column in spec.columns),
            sql.Identifier("staging"),
            sql.Identifier(spec.name),
            sql.Identifier(key),
            assignments,
        )
    )
