from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from api.intelligent.domain.datasets import QUERIES
from api.intelligent.infrastructure.ollama import answer_with_ollama


@pytest.mark.parametrize(
    ("row", "expected", "forbidden"),
    [
        (
            {"snapshot_at": datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc), "courses_created_last_30_days": 3},
            "2026-12-21 08:00:00 UTC",
            "unavailable",
        ),
        (
            {"snapshot_at": datetime(2026, 12, 21, 8, 0, tzinfo=timezone.utc), "courses_created_last_30_days": None},
            "creation dates are incomplete",
            "3 courses",
        ),
        (
            {"snapshot_at": None, "courses_created_last_30_days": 0},
            "no sync has completed",
            "3 courses",
        ),
    ],
)
def test_summary_answer_discloses_snapshot_and_rejects_unavailable_data(monkeypatch, settings, row, expected, forbidden):
    def build_agent(_url, _model, tenant, reader):
        def run(_question):
            reader(QUERIES["mart.course_creation_summary"], tenant, 1)
            return SimpleNamespace(output="3 courses")

        return SimpleNamespace(run_sync=run)

    monkeypatch.setattr("api.intelligent.infrastructure.ollama.answer.build_agent", build_agent)
    monkeypatch.setattr("api.intelligent.infrastructure.ollama.answer.strip_provider_keys", lambda: None)
    answer = answer_with_ollama(settings, "tenant", "How many courses?", lambda *_args: [row])
    assert expected in answer
    assert forbidden not in answer
