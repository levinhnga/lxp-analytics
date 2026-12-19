from fastapi.testclient import TestClient

from api.analytics.domain.payloads import activity_payload, country_payload
from api.analytics.domain.webhooks import sign_body
from api.analytics.infrastructure.webhook_store import MemoryWebhookStore
from api.analytics.presentation.app import create_analytics_app
from tests.conftest import NOW, TENANT, OTHER, USER


class Store:
    def learners_by_country(self, tenant_id, reference):
        assert tenant_id == TENANT
        return country_payload([{"region": "Asia", "country": "Vietnam", "user_count": 2}])

    def learning_activity(self, tenant_id, reference, limit, offset):
        return activity_payload(
            [
                {
                    "source_id": "attempt:1",
                    "activity_kind": "attempt",
                    "user_id": USER,
                    "course_id": 4,
                    "lesson_id": 5,
                    "occurred_at": NOW,
                    "passed": True,
                    "runtime_ms": None,
                }
            ]
        )

    def subscriptions(self, tenant_id, limit, offset):
        return {"rows": []}

    def campaign_deliveries(self, tenant_id, limit, offset):
        return {
            "rows": [
                {
                    "deliveryId": "recipient:1",
                    "campaignId": 3,
                    "status": "sent",
                    "sentAt": None,
                    "openedAt": None,
                    "clickedAt": None,
                }
            ]
        }

    def prompt_usage(self, tenant_id):
        return {"totalRequests": 4, "rows": [{"promptSectionId": 2, "requestCount": 4}]}


def client(settings):
    hooks = MemoryWebhookStore()
    calls = []

    def sender(url, body, headers):
        calls.append((url, body, headers))

    app = create_analytics_app(settings, Store(), lambda: False, hooks, sender)
    return TestClient(app), hooks, calls


def test_missing_tenant_is_rejected(settings):
    api, _, _ = client(settings)
    response = api.get("/v1/datasets/learners-by-country")
    assert response.status_code == 400
    assert response.json()["detail"] == "X-Tenant-Id is required"


def test_country_report_and_csv_are_tenant_scoped(settings):
    api, _, _ = client(settings)
    headers = {"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"}
    response = api.get("/v1/datasets/learners-by-country", headers=headers)
    assert response.status_code == 200
    assert response.json() == {
        "totalUsers": 2,
        "countries": [{"region": "Asia", "country": "Vietnam", "userCount": 2}],
    }
    exported = api.get("/v1/datasets/learners-by-country/export", headers=headers)
    assert "Vietnam" in exported.text
    assert exported.headers["content-type"].startswith("text/csv")


def test_api_key_must_match_tenant(settings):
    api, _, _ = client(settings)
    response = api.get(
        "/v1/datasets/subscriptions",
        headers={"X-Tenant-Id": OTHER, "X-Api-Key": "top-secret"},
    )
    assert response.status_code == 403


def test_health_does_not_require_a_tenant(settings):
    api, _, _ = client(settings)
    response = api.get("/health")
    assert response.status_code == 200
    assert response.json()["database"] is False


def test_webhook_fanout_signs_the_body_and_omits_people(settings):
    api, hooks, calls = client(settings)
    created = api.post(
        "/v1/webhooks",
        headers={"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"},
        json={"url": "http://127.0.0.1:9000/hook", "events": ["dataset.refreshed"]},
    )
    assert created.status_code == 201
    fanout = api.post(
        "/internal/webhooks/fanout",
        headers={"X-Internal-Token": "internal-token"},
        json={"event": "dataset.refreshed", "dataset": "all", "tenants": [TENANT]},
    )
    assert fanout.json() == {"sent": 1, "failed": 0}
    url, body, headers = calls[0]
    assert url == "http://127.0.0.1:9000/hook"
    assert b"email" not in body.lower()
    assert headers["X-Simzy-Signature"] == sign_body("signing-secret", headers["X-Simzy-Timestamp"], body)
    assert hooks.list(TENANT)


def test_prompt_usage_stays_on_section_counts(settings):
    api, _, _ = client(settings)
    response = api.get(
        "/v1/datasets/prompt-usage",
        headers={"X-Tenant-Id": TENANT, "X-Api-Key": "top-secret"},
    )
    assert response.status_code == 200
    assert response.json() == {"totalRequests": 4, "rows": [{"promptSectionId": 2, "requestCount": 4}]}
    assert "email" not in response.text
