from types import SimpleNamespace

import airbyte.sync as sync


class FakeContext:
    def __init__(self, events):
        self.events = events

    def __enter__(self):
        return object()

    def __exit__(self, *_args):
        return False


def test_sync_marks_batch_ready_only_after_dbt_build(monkeypatch):
    events = []
    metric = SimpleNamespace(inc=lambda: events.append("metric"))
    monkeypatch.setattr(sync, "ensure_connection", lambda _settings: events.append("ensure") or "id")
    monkeypatch.setattr(sync, "run_sync", lambda *_args: events.append("airbyte"))
    monkeypatch.setattr(sync, "load_from_landing", lambda _settings: events.append("load") or ["tenant"])
    monkeypatch.setattr(sync, "_warehouse_connection", lambda _dsn: FakeContext(events))
    monkeypatch.setattr(sync, "_build_kpis", lambda: events.append("dbt"))
    monkeypatch.setattr(sync, "mark_batch_ready", lambda _connection: events.append("ready"))
    monkeypatch.setattr(sync, "notify_refresh", lambda *_args: events.append("notify"))
    monkeypatch.setattr(sync, "_write_insights", lambda _settings: events.append("insights"))
    monkeypatch.setattr(sync, "LOADS", SimpleNamespace(labels=lambda *_args: metric))

    tenants = sync.sync_warehouse(SimpleNamespace(postgres_dsn="postgresql://test"))

    assert tenants == ["tenant"]
    assert events == [
        "ensure",
        "airbyte",
        "load",
        "dbt",
        "ready",
        "metric",
        "notify",
        "insights",
    ]
