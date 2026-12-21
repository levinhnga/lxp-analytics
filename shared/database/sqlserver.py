import re


def identity_users_table(identity_tables: str) -> str:
    tables = {"aspnet": "AspNetUsers", "app": "AppUsers"}
    if identity_tables not in tables:
        raise ValueError("LXP_IDENTITY_TABLES must be aspnet or app")
    return tables[identity_tables]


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
