from api.analytics.infrastructure.webhook_store import MemoryWebhookStore
from tests.conftest import OTHER, TENANT


def test_memory_store_lists_and_deletes_one_tenant():
    store = MemoryWebhookStore()
    store.add({"id": "1", "tenantId": TENANT, "url": "http://127.0.0.1:9000/hook", "events": ["dataset.refreshed"]})
    store.add({"id": "2", "tenantId": OTHER, "url": "http://127.0.0.1:9001/hook", "events": ["dataset.refreshed"]})
    assert [row["id"] for row in store.list(TENANT)] == ["1"]
    store.delete(TENANT, "1")
    assert store.list(TENANT) == []
    assert store.list(OTHER)[0]["id"] == "2"
