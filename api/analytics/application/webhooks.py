from __future__ import annotations

import logging

from api.analytics.domain.webhooks import build_event, deliver, new_webhook_id, validate_webhook_url

logger = logging.getLogger("simzy.analytics")


def register_webhook(store, tenant_id: str, url: str, events) -> dict:
    checked = validate_webhook_url(url)
    if not isinstance(events, list) or not events:
        raise ValueError("events must be a list")
    hook = {"id": new_webhook_id(), "tenantId": tenant_id, "url": checked, "events": events}
    store.add(hook)
    return hook


def fanout_webhooks(store, secret: str, body: dict, sender) -> dict:
    event_name = str(body.get("event") or "dataset.refreshed")
    dataset = str(body.get("dataset") or "all")
    sent = 0
    failed = 0
    for tenant_id in body.get("tenants") or []:
        payload = build_event(str(tenant_id), dataset)
        for hook in store.list(str(tenant_id)):
            if event_name not in hook["events"]:
                continue
            try:
                deliver(hook["url"], secret, payload, sender)
                sent += 1
            except Exception as exc:
                failed += 1
                logger.warning("webhook delivery failed: %s", type(exc).__name__)
    return {"sent": sent, "failed": failed}
