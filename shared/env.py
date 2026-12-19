from __future__ import annotations

from pathlib import Path
from uuid import UUID


def parse_env_file(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def parse_api_keys(raw: str) -> dict[str, str]:
    """Map a raw API key to the one tenant it may read."""
    keys: dict[str, str] = {}
    if not raw.strip():
        return keys
    for item in raw.split(","):
        item = item.strip()
        if not item:
            continue
        if ":" not in item:
            raise ValueError("API keys must look like <tenant-uuid>:<key>")
        tenant, key = item.split(":", 1)
        tenant = str(UUID(tenant.strip()))
        key = key.strip()
        if not key:
            raise ValueError("API keys must look like <tenant-uuid>:<key>")
        keys[key] = tenant
    return keys


def assert_private(path: Path) -> None:
    mode = path.stat().st_mode & 0o777
    if mode & 0o077:
        raise PermissionError(f"{path} must be mode 600")
