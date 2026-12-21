from __future__ import annotations

from datetime import datetime, timezone

from api.intelligent.domain.datasets import (
    INCOMPLETE_COURSE_DATES,
    NO_SNAPSHOT,
    QUERIES,
    SNAPSHOT_SUMMARIES,
    summary_unavailability,
)

_UNAVAILABLE_ANSWERS = {
    NO_SNAPSHOT: "The warehouse data is unavailable because no sync has completed successfully.",
    INCOMPLETE_COURSE_DATES: "The course creation count is unavailable because creation dates are incomplete.",
}


class SnapshotTracker:
    def __init__(self, reader):
        self.reader = reader
        self.snapshots: set[datetime] = set()
        self.unavailable_reason: str | None = None

    def read(self, statement, tenant_id, limit):
        rows = self.reader(statement, tenant_id, limit)
        name = next((name for name in SNAPSHOT_SUMMARIES if statement == QUERIES[name]), None)
        if name is None or not rows:
            return rows

        reason = summary_unavailability(name, rows)
        if reason == NO_SNAPSHOT:
            self.unavailable_reason = _UNAVAILABLE_ANSWERS[reason]
            return rows

        snapshot = rows[0]["snapshot_at"]
        if not isinstance(snapshot, datetime) or snapshot.utcoffset() is None:
            raise ValueError("Warehouse snapshot timestamp must be timezone-aware")
        self.snapshots.add(snapshot.astimezone(timezone.utc))
        if reason:
            self.unavailable_reason = _UNAVAILABLE_ANSWERS[reason]
        return rows

    def append_snapshot(self, answer: str) -> str:
        if not self.snapshots:
            return answer
        times = ", ".join(moment.strftime("%Y-%m-%d %H:%M:%S UTC") for moment in sorted(self.snapshots))
        return f"{answer}\nLast successful warehouse sync: {times}. This data is not live."
