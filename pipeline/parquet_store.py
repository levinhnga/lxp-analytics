from __future__ import annotations

from pathlib import Path
from uuid import UUID

from pipeline.tables import TABLES, TABLES_BY_NAME, TableSpec, assert_safe_records


def write_parquet(directory: Path, frames: dict[str, list[dict]]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, records in frames.items():
        sink = ParquetSink(directory, TABLES_BY_NAME[name])
        sink.write(records)
        sink.close()


class ParquetSink:
    def __init__(self, directory: Path, spec: TableSpec, schema: dict | None = None):
        self.path = directory / f"{spec.name}.parquet"
        self.spec = spec
        self.schema = schema
        self.writer = None

    def write(self, records: list[dict]) -> None:
        import polars as pl

        assert_safe_records(records)
        columns = self.spec.columns
        if records:
            normalized = [
                {key: str(value) if isinstance(value, UUID) else value for key, value in row.items()}
                for row in records
            ]
            frame = pl.from_dicts(normalized, schema=self.schema, infer_schema_length=None).select(list(columns))
        elif self.schema is not None:
            frame = pl.DataFrame(schema=self.schema)
        else:
            frame = pl.DataFrame({column: [] for column in columns})
        table = frame.to_arrow()
        if self.writer is None:
            import pyarrow.parquet as pq

            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.writer = pq.ParquetWriter(self.path, table.schema)
        self.writer.write_table(table)

    def close(self) -> None:
        if self.writer is None:
            self.write([])
        self.writer.close()
        self.writer = None


def export_raw_parquet(connection, directory: Path, page_size: int) -> None:
    import polars as pl
    from psycopg.rows import dict_row

    data_types = {
        "uuid": pl.String,
        "text": pl.String,
        "integer": pl.Int64,
        "bigint": pl.Int64,
        "boolean": pl.Boolean,
        "double precision": pl.Float64,
        "timestamp with time zone": pl.Datetime("us", "UTC"),
    }
    columns = connection.execute(
        "SELECT table_name, column_name, data_type FROM information_schema.columns WHERE table_schema = 'raw'"
    ).fetchall()
    column_types = {(table, column): data_type for table, column, data_type in columns}
    directory.mkdir(parents=True, exist_ok=True)
    for spec in TABLES:
        schema = {
            column: data_types[column_types[(spec.name, column)]]
            for column in spec.columns
        }
        sink = ParquetSink(directory, spec, schema)
        cursor = None
        key = spec.key[0]
        while True:
            rows = _raw_page(connection, spec, key, page_size, cursor, dict_row)
            if not rows:
                break
            sink.write(rows)
            cursor = rows[-1][key]
            if len(rows) < page_size:
                break
        sink.close()


def _raw_page(connection, spec: TableSpec, key: str, page_size: int, cursor, dict_row) -> list[dict]:
    from psycopg import sql

    columns = sql.SQL(", ").join(sql.Identifier(column) for column in spec.columns)
    table = sql.SQL("{}.{}").format(sql.Identifier("raw"), sql.Identifier(spec.name))
    order = sql.Identifier(key)
    if cursor is None:
        statement = sql.SQL("SELECT {} FROM {} ORDER BY {} LIMIT %s").format(columns, table, order)
        params = (page_size,)
    else:
        statement = sql.SQL("SELECT {} FROM {} WHERE {} > %s ORDER BY {} LIMIT %s").format(
            columns, table, order, order
        )
        params = (cursor, page_size)
    with connection.cursor(row_factory=dict_row) as handle:
        handle.execute(statement, params)
        return list(handle.fetchall())
