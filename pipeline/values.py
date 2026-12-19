from __future__ import annotations

from datetime import datetime, timezone
from uuid import UUID


def tenant_id(row: dict) -> str | None:
    if row.get("tenant_id") is None:
        return None
    return as_uuid(row["tenant_id"])


def text(value) -> str | None:
    if value is None:
        return None
    cleaned = str(value).strip()
    return cleaned or None


def as_uuid(value) -> str:
    return str(UUID(str(value))).lower()


def as_int(value):
    if value is None or value == "":
        return None
    return int(value)


def as_float(value):
    if value is None or value == "":
        return None
    return float(value)


def as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return bool(int(value))


def as_dt(value):
    if value is None or value == "":
        return None
    if not isinstance(value, datetime):
        raise TypeError("expected a datetime")
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
