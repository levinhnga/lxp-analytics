from __future__ import annotations

import hashlib
import hmac
import json
from datetime import datetime, timezone
from urllib.parse import urlparse
from uuid import uuid4


class WebhookRejected(ValueError):
    pass


def validate_webhook_url(url: str) -> str:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if parsed.scheme not in {"http", "https"} or not host:
        raise WebhookRejected("Webhook URL must be http or https")
    if host in {"169.254.169.254", "metadata.google.internal"}:
        raise WebhookRejected("Webhook URL is not allowed")
    return url.strip()


def sign_body(secret: str, timestamp: str, body: bytes) -> str:
    digest = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def build_event(tenant_id: str, dataset: str, now: datetime | None = None) -> dict:
    moment = now or datetime.now(timezone.utc)
    return {
        "event": "dataset.refreshed",
        "tenantId": tenant_id,
        "dataset": dataset,
        "sentAt": moment.isoformat(),
    }


def deliver(url: str, secret: str, payload: dict, post) -> None:
    body = json.dumps(payload, separators=(",", ":")).encode()
    timestamp = payload["sentAt"]
    headers = {
        "Content-Type": "application/json",
        "X-Simzy-Timestamp": timestamp,
        "X-Simzy-Signature": sign_body(secret, timestamp, body),
    }
    post(url, body, headers)


def new_webhook_id() -> str:
    return str(uuid4())
