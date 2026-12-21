from types import SimpleNamespace
from uuid import uuid4

import airbyte.sync as sync
import pipeline.gx.history as history
import pytest


class FakeContext:
    def __init__(self, events):
        self.events = events

    def __enter__(self):
        return object()

    def __exit__(self, *_args):
        return False


def test_sync_marks_batch_ready_only_after_dbt_build(monkeypatch):
    events = []
    run_id = uuid4()
    metric = SimpleNamespace(inc=lambda: events.append("metric"))
    monkeypatch.setattr(sync, "ensure_connection", lambda _settings: events.append("ensure") or "id")
    monkeypatch.setattr(sync, "run_sync", lambda *_args: events.append("airbyte"))
    monkeypatch.setattr(sync, "load_from_landing", lambda _settings: events.append("load") or (["tenant"], run_id))
    monkeypatch.setattr(sync, "_warehouse_connection", lambda _dsn: FakeContext(events))
    monkeypatch.setattr(sync, "_build_kpis", lambda: events.append("dbt"))
    monkeypatch.setattr(history, "mark_succeeded", lambda _connection, _run_id: events.append("quality_success"))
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
        "insights",
        "quality_success",
        "ready",
        "metric",
        "notify",
    ]


def test_sync_does_not_build_kpis_when_landing_validation_fails(monkeypatch):
    monkeypatch.setattr(sync, "ensure_connection", lambda _settings: "id")
    monkeypatch.setattr(sync, "run_sync", lambda *_args: None)

    def reject_landing(_settings):
        raise RuntimeError("landing validation failed")

    monkeypatch.setattr(sync, "load_from_landing", reject_landing)
    monkeypatch.setattr(sync, "_build_kpis", lambda: pytest.fail("dbt must not run"))

    with pytest.raises(RuntimeError, match="landing validation failed"):
        sync.sync_warehouse(SimpleNamespace(postgres_dsn="postgresql://test"))


def test_sync_does_not_publish_success_when_dbt_fails(monkeypatch):
    monkeypatch.setattr(sync, "ensure_connection", lambda _settings: "id")
    monkeypatch.setattr(sync, "run_sync", lambda *_args: None)
    monkeypatch.setattr(sync, "load_from_landing", lambda _settings: (["tenant"], uuid4()))

    def fail_build():
        raise RuntimeError("dbt failed")

    monkeypatch.setattr(sync, "_build_kpis", fail_build)
    monkeypatch.setattr(sync, "_warehouse_connection", lambda _dsn: pytest.fail("must not mark a failed batch ready"))

    with pytest.raises(RuntimeError, match="dbt failed"):
        sync.sync_warehouse(SimpleNamespace(postgres_dsn="postgresql://test"))


def test_sync_does_not_publish_success_when_insights_fail(monkeypatch):
    monkeypatch.setattr(sync, "ensure_connection", lambda _settings: "id")
    monkeypatch.setattr(sync, "run_sync", lambda *_args: None)
    monkeypatch.setattr(sync, "load_from_landing", lambda _settings: (["tenant"], uuid4()))
    monkeypatch.setattr(sync, "_build_kpis", lambda: None)

    def fail_insights(_settings):
        raise RuntimeError("insights failed")

    monkeypatch.setattr(sync, "_write_insights", fail_insights)
    monkeypatch.setattr(sync, "_warehouse_connection", lambda _dsn: pytest.fail("must not mark a failed batch ready"))

    with pytest.raises(RuntimeError, match="insights failed"):
        sync.sync_warehouse(SimpleNamespace(postgres_dsn="postgresql://test"))


def test_dbt_uses_configured_project_directory(monkeypatch, tmp_path):
    (tmp_path / "dbt_project.yml").write_text("name: test\n")
    monkeypatch.setenv("DBT_PROJECT_DIR", str(tmp_path))
    calls = []
    monkeypatch.setattr(sync.subprocess, "run", lambda command, check: calls.append((command, check)))

    sync._build_kpis()

    command, check = calls[0]
    assert check is True
    assert command[command.index("--project-dir") + 1] == str(tmp_path)
    assert command[command.index("--profiles-dir") + 1] == str(tmp_path)


def test_dbt_reports_missing_project(monkeypatch, tmp_path):
    monkeypatch.setenv("DBT_PROJECT_DIR", str(tmp_path))
    with pytest.raises(RuntimeError, match="dbt project not found"):
        sync._build_kpis()
