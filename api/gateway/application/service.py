from collections.abc import Awaitable, Callable
from api.gateway.application.models import GatewayResponse, Target
from api.gateway.application.ports import TenantLookup, TokenVerifier, UpstreamClient
from api.gateway.domain.access import authorize_tenant
from api.gateway.domain.errors import MissingToken


class GatewayService:
    def __init__(
        self,
        verifier: TokenVerifier,
        tenants: TenantLookup,
        upstream: UpstreamClient,
        api_keys: dict[str, str],
    ):
        self.verifier = verifier
        self.tenants = tenants
        self.upstream = upstream
        self.api_keys = api_keys

    async def forward(
        self,
        target: Target,
        method: str,
        path: str,
        query: list[tuple[str, str]],
        body: Callable[[], Awaitable[bytes]],
        content_type: str | None,
        authorization: str | None,
        selected_tenant: str | None,
    ) -> GatewayResponse:
        if not authorization or not authorization.lower().startswith("bearer ") or not authorization[7:].strip():
            raise MissingToken()
        user_id = self.verifier.verify(authorization[7:].strip())
        tenant, api_key = authorize_tenant(await self.tenants.find_tenant(user_id), selected_tenant, self.api_keys)
        return await self.upstream.forward(target, method, path, query, await body(), content_type, tenant, api_key)
