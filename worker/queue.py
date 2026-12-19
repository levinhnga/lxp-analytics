from __future__ import annotations

import json


class ValkeyQueue:
    def __init__(self, url: str):
        import valkey

        self.client = valkey.Valkey.from_url(url, socket_timeout=30)

    def enqueue(self, job: dict, dedupe_key: str | None = None) -> bool:
        if dedupe_key and not self.client.set(f"simzy:dedupe:{dedupe_key}", "1", nx=True):
            return False
        self.client.lpush("simzy:jobs", json.dumps(job))
        return True

    def pop(self, timeout: int = 5) -> dict | None:
        try:
            item = self.client.brpop(["simzy:jobs"], timeout=timeout)
        except Exception as exc:
            if type(exc).__name__ != "TimeoutError":
                raise
            return None
        if not item:
            return None
        payload = item[1]
        if isinstance(payload, bytes):
            payload = payload.decode()
        return json.loads(payload)
