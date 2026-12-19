from api.analytics.domain.payloads import (
    activity_payload,
    country_payload,
    delivery_payload,
    prompt_usage_payload,
    subscription_payload,
)
from tests.conftest import NOW, USER


def test_country_payload_counts_users():
    payload = country_payload(
        [
            {"region": "Asia", "country": "Vietnam", "user_count": 2},
            {"region": "Asia", "country": "Japan", "user_count": 3},
        ]
    )
    assert payload["totalUsers"] == 5
    assert payload["countries"][0]["userCount"] == 2


def test_activity_payload_uses_api_field_names():
    payload = activity_payload(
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
    assert payload["rows"][0]["sourceId"] == "attempt:1"
    assert payload["rows"][0]["occurredAt"] == NOW.isoformat()


def test_subscription_and_delivery_payloads_keep_status_fields():
    subscriptions = subscription_payload(
        [
            {
                "subscription_id": 1,
                "user_id": USER,
                "package_name": "Pro",
                "is_paid": True,
                "is_active": True,
                "start_date": NOW,
                "end_date": None,
                "cancelled_at": None,
            }
        ]
    )
    deliveries = delivery_payload(
        [
            {
                "delivery_id": "recipient:1",
                "campaign_id": 3,
                "status": "sent",
                "sent_at": None,
                "opened_at": None,
                "clicked_at": None,
            }
        ]
    )
    assert subscriptions["rows"][0]["packageName"] == "Pro"
    assert deliveries["rows"][0]["deliveryId"] == "recipient:1"


def test_prompt_usage_payload_sums_section_counts():
    payload = prompt_usage_payload([{"prompt_section_id": 2, "request_count": 4}])
    assert payload == {"totalRequests": 4, "rows": [{"promptSectionId": 2, "requestCount": 4}]}
