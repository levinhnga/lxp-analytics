import pytest
import uvicorn

from api.gateway import bootstrap


@pytest.mark.parametrize(
    ("intelligent_url", "legacy_url", "expected"),
    [
        (None, None, "http://127.0.0.1:8092"),
        (None, "http://legacy.test", "http://legacy.test"),
        ("http://intelligent.test", "http://legacy.test", "http://intelligent.test"),
    ],
)
def test_intelligent_url_configuration(monkeypatch, intelligent_url, legacy_url, expected):
    monkeypatch.setenv("LXP_JWT_KEY", "test-key")
    monkeypatch.setenv("LXP_JWT_ISSUER", "test-issuer")
    monkeypatch.setenv("LXP_GATEWAY_SQL_CONNECTION", "test-connection")
    monkeypatch.setenv("ANALYTICS_API_KEYS", "")
    monkeypatch.setenv("GATEWAY_ALLOWED_ORIGINS", "")
    monkeypatch.delenv("INTELLIGENT_URL", raising=False)
    monkeypatch.delenv("AI_URL", raising=False)
    if intelligent_url is not None:
        monkeypatch.setenv("INTELLIGENT_URL", intelligent_url)
    if legacy_url is not None:
        monkeypatch.setenv("AI_URL", legacy_url)

    urls = []
    monkeypatch.setattr(bootstrap, "JwtTokenVerifier", lambda *args: object())
    monkeypatch.setattr(bootstrap, "SqlTenantLookup", lambda *args: object())
    monkeypatch.setattr(bootstrap, "HttpUpstreamClient", lambda *args: urls.append(args) or object())
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: None)

    bootstrap.main()

    assert urls[0][1] == expected
