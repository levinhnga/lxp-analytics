from __future__ import annotations

import logging

from shared.http.api import ApiClient

logger = logging.getLogger("simzy.worker")


def notify_refresh(settings, tenants: list[str]) -> None:
    if not settings.internal_token or not tenants:
        return
    try:
        ApiClient(settings.analytics_url).post(
            "/internal/webhooks/fanout",
            json={"event": "dataset.refreshed", "dataset": "all", "tenants": tenants},
            headers={"X-Internal-Token": settings.internal_token},
            timeout=5.0,
        )
    except Exception as exc:
        logger.warning("webhook fanout skipped: %s", type(exc).__name__)
