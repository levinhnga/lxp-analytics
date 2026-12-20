class GatewayError(Exception):
    pass


class MissingToken(GatewayError):
    pass


class InvalidToken(GatewayError):
    pass


class AccessDenied(GatewayError):
    pass


class InvalidTenant(GatewayError):
    pass


class TenantMismatch(GatewayError):
    pass


class TenantNotConfigured(GatewayError):
    pass


class IdentityUnavailable(GatewayError):
    pass


class UpstreamTimeout(GatewayError):
    pass


class UpstreamUnavailable(GatewayError):
    pass
