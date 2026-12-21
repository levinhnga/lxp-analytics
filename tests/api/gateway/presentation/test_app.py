from datetime import datetime, timedelta, timezone

import anyio
import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

from api.gateway.application.service import GatewayService
from api.gateway.domain.errors import IdentityUnavailable
from api.gateway.infrastructure.token import JwtTokenVerifier, PRIMARY_SID
from api.gateway.infrastructure.upstream import HttpUpstreamClient
from api.gateway.presentation.app import create_gateway_app
from tests.api.gateway.helpers import ISSUER, KEY, token
from tests.conftest import OTHER, TENANT, USER


def make_client(handler, lookup=lambda _: TENANT, keys=None):
    class Tenants:
        async def find_tenant(self, user_id):
            return lookup(user_id)

    service = GatewayService(
        JwtTokenVerifier(KEY, ISSUER),
        Tenants(),
        HttpUpstreamClient("http://analytics.test", "http://intelligent.test", httpx.MockTransport(handler)),
        {"server-secret": TENANT} if keys is None else keys,
    )
    return TestClient(create_gateway_app(service))


def test_routes_with_verified_user_tenant_and_server_key():
    calls = []

    def handler(request):
        calls.append(request)
        assert request.headers["x-tenant-id"] == TENANT
        assert request.headers["x-api-key"] == "server-secret"
        assert "authorization" not in request.headers
        return httpx.Response(200, json={"answer": "ok"})

    def lookup(user_id):
        assert user_id == USER
        return TENANT

    client = make_client(handler, lookup)
    headers = {"Authorization": f"Bearer {token()}", "X-Tenant-Id": TENANT}
    response = client.get("/v1/datasets/prompt-usage?limit=5", headers=headers)
    assert response.status_code == 200
    assert str(calls[-1].url) == "http://analytics.test/v1/datasets/prompt-usage?limit=5"
    response = client.post("/v1/ask", headers=headers, json={"question": "hello"})
    assert response.json() == {"answer": "ok"}
    assert str(calls[-1].url) == "http://intelligent.test/v1/ask"
    assert calls[-1].read() == b'{"question":"hello"}'


def test_export_preserves_query_response_status_and_headers():
    def handler(request):
        assert list(request.url.params.multi_items()) == [("tag", "a"), ("tag", "b")]
        return httpx.Response(
            206,
            content=b"report",
            headers={"content-type": "text/csv", "content-disposition": 'attachment; filename="report.csv"'},
        )

    response = make_client(handler).get(
        "/v1/datasets/learners-by-country/export?tag=a&tag=b",
        headers={"Authorization": f"Bearer {token()}"},
    )
    assert response.status_code == 206
    assert response.content == b"report"
    assert response.headers["content-type"] == "text/csv"
    assert response.headers["content-disposition"] == 'attachment; filename="report.csv"'
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(
    "bearer",
    [
        "",
        "invalid",
        token(exp=datetime.now(timezone.utc) - timedelta(seconds=1)),
        token(iss="wrong"),
        token(aud="wrong"),
        token(**{PRIMARY_SID: "invalid"}),
        jwt.encode({"iss": ISSUER, "aud": ISSUER, PRIMARY_SID: USER}, KEY, algorithm="HS256"),
        jwt.encode(
            {"iss": ISSUER, "aud": ISSUER, PRIMARY_SID: USER, "exp": datetime.now(timezone.utc) + timedelta(minutes=5)},
            "a-different-signing-key-of-32-bytes", algorithm="HS256",
        ),
    ],
)
def test_invalid_token_does_not_query_database_or_upstream(bearer):
    def unexpected(_):
        raise AssertionError("Unexpected call")

    response = make_client(unexpected, lookup=unexpected).get(
        "/v1/datasets/prompt-usage", headers={"Authorization": f"Bearer {bearer}"}
    )
    assert response.status_code == 401


@pytest.mark.parametrize("tenant,status", [(OTHER, 403), ("not-a-uuid", 400)])
def test_selected_tenant_must_match_account(tenant, status):
    def unexpected(_):
        raise AssertionError("Unexpected upstream call")

    response = make_client(unexpected).get(
        "/v1/datasets/prompt-usage",
        headers={"Authorization": f"Bearer {token()}", "X-Tenant-Id": tenant},
    )
    assert response.status_code == status


def test_denied_user_and_missing_tenant_key_fail_closed():
    def unexpected(_):
        raise AssertionError("Unexpected upstream call")

    headers = {"Authorization": f"Bearer {token()}"}
    assert make_client(unexpected, lookup=lambda _: None).get("/v1/datasets/prompt-usage", headers=headers).status_code == 403
    assert make_client(unexpected, keys={}).get("/v1/datasets/prompt-usage", headers=headers).status_code == 403


def test_database_and_upstream_errors_are_explicit():
    def unavailable(_):
        raise IdentityUnavailable()

    headers = {"Authorization": f"Bearer {token()}"}
    assert make_client(unavailable, lookup=unavailable).get("/v1/datasets/prompt-usage", headers=headers).status_code == 503

    def upstream_unavailable(request):
        raise httpx.ConnectError("unavailable", request=request)

    client = make_client(upstream_unavailable)
    assert client.get("/v1/datasets/prompt-usage", headers=headers).status_code == 502
    assert client.get("/v1/datasets/internal", headers=headers).status_code == 404
    assert client.post("/internal/webhooks/fanout", headers=headers).status_code == 404


def test_ask_has_a_longer_upstream_timeout_and_reports_timeouts():
    timeouts = []

    def handler(request):
        timeouts.append(request.extensions["timeout"]["read"])
        if request.url.path == "/v1/ask":
            raise httpx.ReadTimeout("timed out", request=request)
        return httpx.Response(200, json={})

    client = make_client(handler)
    headers = {"Authorization": f"Bearer {token()}"}
    response = client.post("/v1/ask", headers=headers, json={"question": "hello"})
    assert response.status_code == 504
    assert response.json() == {"detail": "Upstream service timed out"}
    assert client.get("/v1/datasets/prompt-usage", headers=headers).status_code == 200
    assert timeouts == [300, 120]


def test_ask_enforces_total_upstream_deadline(monkeypatch):
    monkeypatch.setattr("api.gateway.infrastructure.upstream.ASK_TIMEOUT_SECONDS", 0.02)

    async def handler(request):
        await anyio.sleep(0.1)
        return httpx.Response(200, json={"answer": "too late"})

    response = make_client(handler).post(
        "/v1/ask",
        headers={"Authorization": f"Bearer {token()}"},
        json={"question": "hello"},
    )
    assert response.status_code == 504
