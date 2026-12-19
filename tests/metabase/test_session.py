from metabase.session import DEFAULT_ADMIN_EMAIL, admin_email, open_session


class Settings:
    metabase_admin_email = "admin@simzy.local"
    metabase_admin_password = "secret"


class FakeResponse:
    def __init__(self, payload=None, status_code=200):
        self.payload = payload or {}
        self.status_code = status_code

    def json(self):
        return self.payload


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def post(self, path, json=None, timeout=None):
        self.calls.append((path, json, timeout))
        return self.responses.pop(0)


def test_localhost_admin_email_uses_the_local_default():
    assert admin_email(Settings()) == DEFAULT_ADMIN_EMAIL


def test_open_session_logs_in_when_setup_is_already_done():
    client = FakeClient([FakeResponse({"id": "session-1"})])
    assert open_session(client, Settings(), None) == "session-1"
    assert client.calls[0][0] == "/api/session"
