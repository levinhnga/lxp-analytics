import pytest

from api.analytics.application.webhooks import fanout_webhooks, register_webhook
from api.analytics.infrastructure.webhook_store import MemoryWebhookStore
from tests.conftest import TENANT


def test_register_webhook_stores_a_checked_url():
    store = MemoryWebhookStore()
    hook = register_webhook(store, TENANT, "http://127.0.0.1:9000/hook", ["dataset.refreshed"])
    assert hook["tenantId"] == TENANT
    assert store.list(TENANT)[0]["url"] == "http://127.0.0.1:9000/hook"


def test_register_webhook_requires_events():
    with pytest.raises(ValueError):
        register_webhook(MemoryWebhookStore(), TENANT, "http://127.0.0.1:9000/hook", [])


def test_fanout_counts_failed_deliveries():
    store = MemoryWebhookStore()
    register_webhook(store, TENANT, "http://127.0.0.1:9000/hook", ["dataset.refreshed"])

    def sender(url, body, headers):
        raise RuntimeError("down")

    result = fanout_webhooks(
        store,
        "signing-secret",
        {"event": "dataset.refreshed", "dataset": "all", "tenants": [TENANT]},
        sender,
    )
    assert result == {"sent": 0, "failed": 1}
