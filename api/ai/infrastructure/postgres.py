from __future__ import annotations


def postgres_reader(dsn: str):
    def reader(statement: str, tenant_id: str, limit: int) -> list[dict]:
        import psycopg
        from psycopg.rows import dict_row

        with psycopg.connect(dsn, row_factory=dict_row) as connection:
            with connection.cursor() as cursor:
                cursor.execute(statement, (tenant_id, limit))
                return list(cursor.fetchall())

    return reader
