from __future__ import annotations


def fetch_rows(dsn: str, statement: str, params: tuple = ()) -> list[dict]:
    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(dsn, row_factory=dict_row) as connection:
        with connection.cursor() as cursor:
            cursor.execute(statement, params)
            return list(cursor.fetchall())


def execute(dsn: str, statement: str, params: tuple = ()) -> None:
    import psycopg

    with psycopg.connect(dsn) as connection:
        connection.execute(statement, params)
