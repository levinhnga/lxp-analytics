from uuid import UUID

from api.gateway.domain.errors import AccessDenied, InvalidTenant, TenantMismatch, TenantNotConfigured


def authorize_tenant(tenant: str | None, selected_tenant: str | None, api_keys: dict[str, str]) -> tuple[str, str]:
    if not tenant:
        raise AccessDenied()
    if selected_tenant:
        try:
            requested_tenant = str(UUID(selected_tenant))
        except ValueError as exc:
            raise InvalidTenant() from exc
        if requested_tenant != tenant:
            raise TenantMismatch()

    api_key = next((key for key, key_tenant in api_keys.items() if key_tenant == tenant), None)
    if not api_key:
        raise TenantNotConfigured()
    return tenant, api_key
