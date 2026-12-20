import logging

import httpx

from api.gateway.application.models import GatewayResponse, Target
from api.gateway.domain.errors import UpstreamTimeout, UpstreamUnavailable

logger = logging.getLogger("simzy.gateway")


class HttpUpstreamClient:
    def __init__(self, analytics_url: str, intelligent_url: str, transport: httpx.AsyncBaseTransport | None = None):
        self.urls = {"analytics": analytics_url, "intelligent": intelligent_url}
        self.transport = transport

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
    ) -> GatewayResponse:
        try:
            async with httpx.AsyncClient(transport=self.transport, timeout=120, trust_env=False) as client:
                headers = {"X-Tenant-Id": tenant, "X-Api-Key": api_key}
                if content_type:
                    headers["Content-Type"] = content_type
                response = await client.request(
                    method,
                    f"{self.urls[target].rstrip('/')}{path}",
                    params=query,
                    content=body,
                    headers=headers,
                )
        except httpx.TimeoutException as exc:
            logger.warning("Analytics gateway upstream timed out")
            raise UpstreamTimeout() from exc
        except httpx.RequestError as exc:
            logger.warning("Analytics gateway upstream connection failed: %s", type(exc).__name__)
            raise UpstreamUnavailable() from exc

        headers = {
            name: response.headers[name]
            for name in ("content-type", "content-disposition")
            if name in response.headers
        }
        headers["Cache-Control"] = "no-store"
        return GatewayResponse(response.status_code, response.content, headers)
