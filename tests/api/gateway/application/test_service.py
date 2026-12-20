import anyio
import pytest

from api.gateway.application.models import GatewayResponse
from api.gateway.application.service import GatewayService
from api.gateway.domain.errors import TenantMismatch
from tests.conftest import OTHER, TENANT, USER


def test_service_uses_ports_and_does_not_read_body_for_wrong_tenant():
    class Verifier:
        def verify(self, token):
            assert token == "session"
            return USER

    class Tenants:
        async def find_tenant(self, user_id):
            assert user_id == USER
            return TENANT

    class Upstream:
        async def forward(self, *args):
            assert args == ("intelligent", "POST", "/v1/ask", [], b"question", "application/json", TENANT, "key")
            return GatewayResponse(200, b"answer", {})

    async def run():
        service = GatewayService(Verifier(), Tenants(), Upstream(), {"key": TENANT})
        body_read = False

        async def body():
            nonlocal body_read
            body_read = True
            return b"question"

        async def request(selected):
            return await service.forward(
                "intelligent", "POST", "/v1/ask", [], body, "application/json", "Bearer session", selected
            )

        with pytest.raises(TenantMismatch):
            await request(OTHER)
        assert not body_read
        assert (await request(TENANT)).content == b"answer"
        assert body_read

    anyio.run(run)
