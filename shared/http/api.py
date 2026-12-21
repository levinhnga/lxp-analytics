from __future__ import annotations

import httpx


class ApiClient:
    """Generic HTTP client for JSON APIs on a fixed base URL."""

    def __init__(self, base_url: str = "", headers: dict | None = None, timeout: float = 15.0):
        self.base_url = base_url.rstrip("/")
        self.headers = dict(headers or {})
        self.timeout = timeout

    def with_headers(self, headers: dict) -> ApiClient:
        merged = dict(self.headers)
        merged.update(headers)
        return ApiClient(self.base_url, merged, self.timeout)

    def get(self, path: str, timeout: float | None = None, headers: dict | None = None):
        return httpx.get(
            self._url(path),
            headers=self._headers(headers),
            timeout=self._timeout(timeout),
        )

    def post(
        self,
        path: str,
        json: dict | None = None,
        content: bytes | None = None,
        headers: dict | None = None,
        timeout: float | None = None,
        follow_redirects: bool = True,
    ):
        return httpx.post(
            self._url(path),
            headers=self._headers(headers),
            json=json,
            content=content,
            timeout=self._timeout(timeout),
            follow_redirects=follow_redirects,
        )

    def put(
        self,
        path: str,
        json: dict | None = None,
        headers: dict | None = None,
        timeout: float | None = None,
    ):
        return httpx.put(
            self._url(path),
            headers=self._headers(headers),
            json=json,
            timeout=self._timeout(timeout),
        )

    def _url(self, path: str) -> str:
        if path.startswith(("http://", "https://")):
            return path
        if not self.base_url:
            return path
        return f"{self.base_url}/{path.lstrip('/')}"

    def _headers(self, extra: dict | None = None) -> dict | None:
        merged = dict(self.headers)
        if extra:
            merged.update(extra)
        return merged or None

    def _timeout(self, timeout: float | None) -> float:
        return self.timeout if timeout is None else timeout
