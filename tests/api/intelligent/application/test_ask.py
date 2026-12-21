from datetime import datetime, timezone

import pytest

from api.intelligent.application.ask import ask_tenant
from tests.conftest import OTHER, TENANT


def test_ask_tenant_passes_the_postgres_reader(monkeypatch, settings):
    seen = {}

    def fake_answer(loaded, tenant_id, question, reader):
        seen["tenant"] = tenant_id
        seen["question"] = question
        seen["reader"] = reader
        return "4 active learners"

    monkeypatch.setattr("api.intelligent.application.ask.answer_with_ollama", fake_answer)
    monkeypatch.setattr("api.intelligent.application.ask.postgres_reader", lambda dsn: "reader")
    assert ask_tenant(settings, TENANT, "How many learners?") == "4 active learners"
    assert seen == {"tenant": TENANT, "question": "How many learners?", "reader": "reader"}


@pytest.mark.parametrize(
    "question",
    [
        "How many active learners are there today?",
        "How many learners today?",
        "What is today's active learner count?",
        "What is the number of users today in UTC?",
    ],
)
def test_today_count_uses_utc_snapshot_instead_of_the_model(monkeypatch, settings, question):
    period = datetime(2026, 12, 21, tzinfo=timezone.utc)
    snapshot = datetime(2026, 12, 21, 12, 30, tzinfo=timezone.utc)

    def reader(query, tenant, limit):
        assert tenant == TENANT and limit == 1
        assert "mart.learning_activity" in query and "mart.users" in query
        return [{"active_learners": 22, "period_start": period, "snapshot_at": snapshot}]

    monkeypatch.setattr("api.intelligent.application.ask.postgres_reader", lambda dsn: reader)
    monkeypatch.setattr(
        "api.intelligent.application.ask.answer_with_ollama",
        lambda *args: pytest.fail("The model must not invent the daily count"),
    )
    result = ask_tenant(settings, TENANT, question)
    assert "22 distinct learners" in result
    assert "2026-12-21 UTC" in result
    assert "2026-12-21 12:30 UTC" in result
    assert "not live" in result


@pytest.mark.parametrize(
    ("snapshot", "message"),
    [
        (None, "has not completed a sync"),
        (datetime(2026, 12, 20, 23, 59, tzinfo=timezone.utc), "before today"),
    ],
)
def test_today_count_does_not_claim_zero_when_no_current_snapshot(monkeypatch, settings, snapshot, message):
    period = datetime(2026, 12, 21, tzinfo=timezone.utc)
    monkeypatch.setattr(
        "api.intelligent.application.ask.postgres_reader",
        lambda dsn: lambda query, tenant, limit: [
            {"active_learners": 0, "period_start": period, "snapshot_at": snapshot}
        ],
    )
    result = ask_tenant(settings, OTHER, "How many learners today?")
    assert "unavailable" in result
    assert message in result
    assert "0 distinct learners" not in result


def test_zero_is_reported_when_today_has_a_completed_snapshot(monkeypatch, settings):
    period = datetime(2026, 12, 21, tzinfo=timezone.utc)
    monkeypatch.setattr(
        "api.intelligent.application.ask.postgres_reader",
        lambda dsn: lambda query, tenant, limit: [
            {"active_learners": 0, "period_start": period, "snapshot_at": period}
        ],
    )
    assert "0 distinct learners" in ask_tenant(settings, TENANT, "How many learners today?")


def test_specific_activity_question_is_not_silently_counted_as_active_learners(monkeypatch, settings):
    monkeypatch.setattr("api.intelligent.application.ask.postgres_reader", lambda dsn: "reader")
    monkeypatch.setattr(
        "api.intelligent.application.ask.answer_with_ollama",
        lambda *args: pytest.fail("The model must not guess an unsupported daily breakdown"),
    )
    result = ask_tenant(settings, TENANT, "How many learners completed courses today?")
    assert "cannot reliably answer" in result
