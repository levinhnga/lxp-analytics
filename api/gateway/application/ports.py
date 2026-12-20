from typing import Protocol

from api.gateway.application.models import GatewayResponse, Target


class TokenVerifier(Protocol):
    def verify(self, token: str) -> str: ...


class TenantLookup(Protocol):
    async def find_tenant(self, user_id: str) -> str | None: ...


class UpstreamClient(Protocol):
    async def forward(
        self,
        target: Target,
        method: str,
        path: str,
        query: list[tuple[str, str]],
        body: bytes,
        content_type: str | None,
        tenant: str,
        api_key: str,
    ) -> GatewayResponse: ...
