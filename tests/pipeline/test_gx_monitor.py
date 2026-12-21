from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from pipeline.gx import monitor


def test_freshness_allows_exactly_36_hours():
    now = datetime.now(timezone.utc)
    monitor.check_freshness(now - timedelta(hours=36), now)
    with pytest.raises(RuntimeError, match="stale"):
        monitor.check_freshness(now - timedelta(hours=36, seconds=1), now)


@pytest.mark.parametrize("offset", [None, timedelta(seconds=1)])
def test_freshness_rejects_missing_or_future_sync(offset):
    now = datetime.now(timezone.utc)
    with pytest.raises(RuntimeError):
        monitor.check_freshness(None if offset is None else now + offset, now)


def test_monitor_commits_retention_cleanup_before_reporting_staleness(monkeypatch):
    events = []

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            events.append("commit")

        def execute(self, query):
            if query.startswith("SELECT"):
                return SimpleNamespace(fetchone=lambda: (None,))
            events.append(query)

    monkeypatch.setattr(monitor.Settings, "load", lambda: SimpleNamespace(postgres_dsn="local"))
    monkeypatch.setattr(monitor.psycopg, "connect", lambda _dsn: Connection())

    with pytest.raises(RuntimeError, match="never completed"):
        monitor.main()
    assert "interval '30 days'" in events[0]
    assert events[1] == "commit"
