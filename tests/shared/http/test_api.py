from shared.http.api import ApiClient


class FakeResponse:
    def __init__(self, payload=None, status_code=200):
        self.payload = payload or {}
        self.status_code = status_code

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


def test_client_joins_the_base_url_and_sends_headers(monkeypatch):
    calls = []

    def fake_get(url, headers=None, timeout=None):
        calls.append(("GET", url, headers, timeout))
        return FakeResponse({"ok": True})

    monkeypatch.setattr("shared.http.api.httpx.get", fake_get)
    client = ApiClient("http://127.0.0.1:3000/", headers={"X-Metabase-Session": "abc"})
    response = client.get("/api/dashboard", timeout=5.0)
    assert response.json() == {"ok": True}
    assert calls == [("GET", "http://127.0.0.1:3000/api/dashboard", {"X-Metabase-Session": "abc"}, 5.0)]


def test_client_posts_and_puts_json(monkeypatch):
    calls = []

    def fake_post(url, headers=None, json=None, content=None, timeout=None, follow_redirects=True):
        calls.append(("POST", url, json, timeout))
        return FakeResponse({"id": 7})

    def fake_put(url, headers=None, json=None, timeout=None):
        calls.append(("PUT", url, json, timeout))
        return FakeResponse()

    monkeypatch.setattr("shared.http.api.httpx.post", fake_post)
    monkeypatch.setattr("shared.http.api.httpx.put", fake_put)
    client = ApiClient("http://127.0.0.1:3000")
    assert client.post("/api/dashboard", json={"name": "Users by country"}).json()["id"] == 7
    client.put("/api/dashboard/7/cards", json={"cards": []})
    assert calls[0][0] == "POST"
    assert calls[1] == ("PUT", "http://127.0.0.1:3000/api/dashboard/7/cards", {"cards": []}, 15.0)


def test_with_headers_keeps_the_same_base_url():
    client = ApiClient("http://127.0.0.1:3000").with_headers({"X-Metabase-Session": "abc"})
    assert client.base_url == "http://127.0.0.1:3000"
    assert client.headers["X-Metabase-Session"] == "abc"


def test_absolute_urls_are_used_as_written(monkeypatch):
    calls = []

    def fake_post(url, headers=None, json=None, content=None, timeout=None, follow_redirects=True):
        calls.append((url, content, follow_redirects))
        return FakeResponse()

    monkeypatch.setattr("shared.http.api.httpx.post", fake_post)
    ApiClient().post("http://127.0.0.1:9000/hook", content=b"{}", follow_redirects=False)
    assert calls == [("http://127.0.0.1:9000/hook", b"{}", False)]
