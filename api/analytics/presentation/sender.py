from __future__ import annotations

from shared.http.api import ApiClient


def post_webhook(url: str, body: bytes, headers: dict) -> None:
    response = ApiClient().post(
        url,
        content=body,
        headers=headers,
        timeout=5.0,
        follow_redirects=False,
    )
    response.raise_for_status()
