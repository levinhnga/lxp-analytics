import os

from api.gateway.application.service import GatewayService
from api.gateway.infrastructure.identity import SqlTenantLookup
from api.gateway.infrastructure.token import JwtTokenVerifier
from api.gateway.infrastructure.upstream import HttpUpstreamClient
from api.gateway.presentation.app import create_gateway_app
from shared.config.env import parse_api_keys
from shared.http.web import LOCAL_ORIGINS


def main() -> None:
    import uvicorn

    signing_key = os.environ.get("LXP_JWT_KEY", "")
    issuer = os.environ.get("LXP_JWT_ISSUER", "")
    connection_string = os.environ.get("LXP_GATEWAY_SQL_CONNECTION", "")
    identity_tables = os.environ.get("LXP_IDENTITY_TABLES", "aspnet")
    if not signing_key or not issuer or not connection_string:
        raise RuntimeError("LXP_JWT_KEY, LXP_JWT_ISSUER and LXP_GATEWAY_SQL_CONNECTION are required")
    configured_origins = os.environ.get("GATEWAY_ALLOWED_ORIGINS", "").strip()
    origins = [origin.strip() for origin in configured_origins.split(",") if origin.strip()] if configured_origins else LOCAL_ORIGINS
    if "*" in origins:
        raise RuntimeError("GATEWAY_ALLOWED_ORIGINS must not contain a wildcard")

    service = GatewayService(
        verifier=JwtTokenVerifier(signing_key, issuer),
        tenants=SqlTenantLookup(connection_string, identity_tables),
        upstream=HttpUpstreamClient(
            os.environ.get("ANALYTICS_URL", "http://127.0.0.1:8091"),
            os.environ.get("INTELLIGENT_URL", os.environ.get("AI_URL", "http://127.0.0.1:8092")),
        ),
        api_keys=parse_api_keys(os.environ.get("ANALYTICS_API_KEYS", "")),
    )
    uvicorn.run(create_gateway_app(service, origins), host=os.environ.get("BIND_HOST", "127.0.0.1"), port=8094)
