from __future__ import annotations

import hmac
from uuid import UUID

from shared.config.settings import Settings


def tenant_for_key(keys: dict[str, str], presented: str) -> str | None:
    found = None
    for key, tenant in keys.items():
        if hmac.compare_digest(key, presented):
            found = tenant
    return found


def authorize(settings: Settings, tenant_header: str | None, api_key: str | None) -> str:
    if not tenant_header:
        raise PermissionError("tenant-required")
    try:
        tenant = str(UUID(tenant_header))
    except ValueError as exc:
        raise PermissionError("tenant-invalid") from exc
    if not api_key:
        raise PermissionError("key-required")
    mapped = tenant_for_key(settings.api_keys, api_key)
    if mapped is None:
        raise PermissionError("key-invalid")
    if mapped.lower() != tenant.lower():
        raise PermissionError("key-tenant-mismatch")
    return tenant
