from __future__ import annotations

import re
from datetime import timezone

from api.intelligent.domain.datasets import read_named_dataset
from api.intelligent.infrastructure.ollama import answer_with_ollama
from api.intelligent.infrastructure.postgres import postgres_reader


def ask_tenant(settings, tenant_id: str, question: str) -> str:
    reader = postgres_reader(settings.postgres_dsn)
    normalized = re.sub(r"\btoday(?:'s|s)\b", "today", question.lower().replace("\u2019", "'"))
    words = set(re.findall(r"[a-z]+", normalized))
    if _is_active_today_question(words):
        return _active_today_answer(reader, tenant_id)
    if _is_today_learner_count_question(words):
        return (
            "I cannot reliably answer that specific daily learner breakdown from the available data. "
            "Try asking for the overall number of active learners today."
        )
    return answer_with_ollama(settings, tenant_id, question, reader)


def _is_today_learner_count_question(words: set[str]) -> bool:
    return (
        "today" in words
        and bool({"learner", "learners", "people", "user", "users"} & words)
        and bool({"how", "count", "number", "total"} & words)
    )


def _is_active_today_question(words: set[str]) -> bool:
    allowed = {
        "a", "active", "are", "count", "currently", "do", "far", "for", "have", "how", "in",
        "is", "learner", "learners", "many", "me", "number", "of", "our", "people",
        "please", "show", "so", "tenant", "the", "there", "this", "today", "total", "us", "user",
        "users", "utc", "we", "were", "what",
    }
    return (
        "today" in words
        and bool({"learner", "learners", "people", "user", "users"} & words)
        and bool({"how", "count", "number", "total"} & words)
        and words <= allowed
    )


def _active_today_answer(reader, tenant_id: str) -> str:
    rows = read_named_dataset(reader, tenant_id, "kpi.active_learners_today", 1)
    if len(rows) != 1:
        raise ValueError("Today's active learner dataset did not return one row")
    row = rows[0]
    period_start = row["period_start"].astimezone(timezone.utc)
    snapshot = row["snapshot_at"]
    if snapshot is None:
        return "Today's active learner count is unavailable because the warehouse has not completed a sync."
    snapshot = snapshot.astimezone(timezone.utc)
    refreshed = snapshot.strftime("%Y-%m-%d %H:%M UTC")
    if snapshot < period_start:
        return (
            f"Today's active learner count for {period_start:%Y-%m-%d} UTC is unavailable. "
            f"The last completed warehouse sync was {refreshed}, before today."
        )
    return (
        f"For {period_start:%Y-%m-%d} UTC, the warehouse snapshot contains {row['active_learners']} "
        f"distinct learners who logged in or had learning activity. The last completed sync was {refreshed}; "
        "this data is not live."
    )
