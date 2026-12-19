import pytest

from api.analytics.domain.webhooks import WebhookRejected, build_event, sign_body, validate_webhook_url
from tests.conftest import NOW, TENANT


def test_webhook_metadata_address_is_rejected():
    with pytest.raises(WebhookRejected):
        validate_webhook_url("http://169.254.169.254/latest")


def test_webhook_event_contains_no_person_fields():
    event = build_event(TENANT, "all", NOW)
    assert event["tenantId"] == TENANT
    assert "email" not in event
    signature = sign_body("signing-secret", event["sentAt"], b"{}")
    assert signature.startswith("sha256=")
