from __future__ import annotations


class IsolationError(Exception):
    def __init__(self, keys: list[str]):
        super().__init__("tenant isolation check failed")
        self.keys = keys


def validate_batch(rows: list[dict], key_fields: tuple[str, ...]) -> None:
    """Reject a batch that repeats a source key or puts it under two tenants."""
    owners: dict[tuple[str, ...], str] = {}
    cross: list[str] = []
    duplicates: list[str] = []
    for row in rows:
        key = tuple(str(row[field]) for field in key_fields)
        tenant = str(row["tenant_id"])
        previous = owners.get(key)
        label = "|".join(key)
        if previous is None:
            owners[key] = tenant
        elif previous != tenant:
            cross.append(label)
        else:
            duplicates.append(label)
    if cross:
        raise IsolationError(cross)
    if duplicates:
        raise ValueError("duplicate source key")
