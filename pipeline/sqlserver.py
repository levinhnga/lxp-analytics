from __future__ import annotations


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
