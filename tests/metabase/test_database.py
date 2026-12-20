from metabase.database import DATABASE_NAME, ensure_database, tenant_views


class Settings:
    metabase_db_host = "127.0.0.1"
    metabase_db_port = 5433
    metabase_reader_password = "reader"


class FakeResponse:
    def __init__(self, payload=None, status_code=200):
        self.payload = payload if payload is not None else {}
        self.status_code = status_code

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeClient:
    def __init__(self):
        self.posts = []

    def get(self, path, timeout=None):
        if path == "/api/database":
            return FakeResponse({"data": [{"id": 4, "name": DATABASE_NAME}]})
        return FakeResponse([{"name": "learners_by_country__simzy"}])

    def post(self, path, json=None, timeout=None):
        self.posts.append((path, json, timeout))
        return FakeResponse({"id": 9})


def test_existing_database_is_reused():
    client = FakeClient()
    assert ensure_database(client, Settings()) == 4
    assert client.posts == []


def test_tenant_views_come_from_the_metabase_schema():
    assert tenant_views(FakeClient(), 4) == ["learners_by_country__simzy"]
