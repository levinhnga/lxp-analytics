from __future__ import annotations

import re

KEY_NAME = re.compile(r"^[a-z_]+$")
DEFAULT_PAGE_SIZE = 5000
MAX_PAGE_SIZE = 20000


def parse_sqlserver(connection: str) -> dict[str, str | int]:
    parts: dict[str, str] = {}
    for segment in connection.split(";"):
        if "=" not in segment:
            continue
        key, value = segment.split("=", 1)
        parts[key.strip().lower()] = value.strip()
    server = parts.get("server") or parts.get("data source")
    if not server:
        raise ValueError("LXP SQL connection is missing a server")
    server = re.sub(r"(?i)^tcp:", "", server.strip())
    host, _, port = server.partition(",")
    user = parts.get("user id") or parts.get("uid")
    password = parts.get("password") or parts.get("pwd")
    database = parts.get("database") or parts.get("initial catalog")
    if not user or not password or not database:
        raise ValueError("LXP SQL connection is missing a login or database")
    return {
        "server": host,
        "port": int(port or 1433),
        "user": user,
        "password": password,
        "database": database,
    }


def connect_lxp(connection: str):
    import pymssql

    parsed = parse_sqlserver(connection)
    return pymssql.connect(
        server=parsed["server"],
        port=parsed["port"],
        user=parsed["user"],
        password=parsed["password"],
        database=parsed["database"],
        login_timeout=10,
        timeout=120,
    )


def fetch(connection, statement: str, params: tuple = ()) -> list[dict]:
    with connection.cursor(as_dict=True) as cursor:
        cursor.execute(statement, params)
        return [{str(key).lower(): value for key, value in row.items()} for row in cursor.fetchall()]


def page_size(value: int) -> int:
    size = int(value)
    if size < 1 or size > MAX_PAGE_SIZE:
        raise ValueError("EXTRACT_PAGE_SIZE must be between 1 and 20000")
    return size


def page_statement(statement: str, keys: tuple[str, ...], size: int, cursor: str | None) -> tuple[str, tuple]:
    for key in keys:
        if not KEY_NAME.match(key):
            raise ValueError("invalid page key")
    size = page_size(size)
    order = ", ".join(f"page_src.{key}" for key in keys)
    where, params = _cursor_clause(keys, cursor)
    sql = (
        f"SELECT TOP {size} * FROM ({statement}) AS page_src "
        f"{where} ORDER BY {order}"
    )
    return sql, params


def iter_pages(connection, statement: str, keys: tuple[str, ...], size: int, cursor: str | None = None):
    current = cursor or None
    limit = page_size(size)
    while True:
        sql, params = page_statement(statement, keys, limit, current)
        rows = fetch(connection, sql, params)
        if not rows:
            return
        yield rows
        current = encode_cursor(keys, rows[-1])
        if len(rows) < limit:
            return


def encode_cursor(keys: tuple[str, ...], row: dict) -> str:
    return "|".join("" if row.get(key) is None else str(row[key]) for key in keys)


def _cursor_clause(keys: tuple[str, ...], cursor: str | None) -> tuple[str, tuple]:
    if not cursor:
        return "", ()
    values = [_coerce_cursor(part) for part in cursor.split("|")]
    if len(values) != len(keys):
        raise ValueError("page cursor does not match the source key")
    if len(keys) == 1:
        return f"WHERE page_src.{keys[0]} > %s", (values[0],)
    return (
        f"WHERE page_src.{keys[0]} > %s OR (page_src.{keys[0]} = %s AND page_src.{keys[1]} > %s)",
        (values[0], values[0], values[1]),
    )


def _coerce_cursor(value: str):
    if value.isdigit() or (value.startswith("-") and value[1:].isdigit()):
        return int(value)
    return value
