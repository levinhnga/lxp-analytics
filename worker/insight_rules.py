from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta, timezone

SUGGESTION = "This is a suggestion. Applying an audience still happens in lxp-api."


def build_insights(
    activity: list[dict],
    enrollments: list[dict],
    completions: list[dict],
    subscriptions: list[dict],
    now: datetime,
    cutoff: float,
    inactivity_days: int,
    ending_days: int,
) -> list[dict]:
    now = now if now.tzinfo else now.replace(tzinfo=timezone.utc)
    inactive_after = now - timedelta(days=inactivity_days)
    ending_before = now + timedelta(days=ending_days)
    tenants = set()
    last_activity: dict[tuple[str, str], datetime | None] = {}
    enrolled: dict[str, set[tuple[str, int]]] = defaultdict(set)
    completed: dict[str, set[tuple[str, int]]] = defaultdict(set)
    learners: dict[str, set[str]] = defaultdict(set)
    ending: dict[str, int] = defaultdict(int)

    for row in activity:
        tenant = str(row["tenant_id"])
        user = str(row["user_id"])
        tenants.add(tenant)
        learners[tenant].add(user)
        occurred = row.get("occurred_at")
        key = (tenant, user)
        current = last_activity.get(key)
        if occurred is not None and (current is None or occurred > current):
            last_activity[key] = occurred
        elif key not in last_activity:
            last_activity[key] = occurred

    for row in enrollments:
        tenant = str(row["tenant_id"])
        user = str(row["user_id"])
        tenants.add(tenant)
        learners[tenant].add(user)
        enrolled[tenant].add((user, int(row["course_id"])))

    for row in completions:
        tenant = str(row["tenant_id"])
        completed[tenant].add((str(row["user_id"]), int(row["course_id"])))
        tenants.add(tenant)

    for row in subscriptions:
        tenant = str(row["tenant_id"])
        tenants.add(tenant)
        end = row.get("end_date")
        if (
            row.get("is_paid")
            and row.get("is_active")
            and not row.get("cancelled_at")
            and end is not None
            and now <= end <= ending_before
        ):
            ending[tenant] += 1

    insights = []
    for tenant in sorted(tenants):
        inactive = 0
        for user in learners[tenant]:
            last = last_activity.get((tenant, user))
            if last is None or last < inactive_after:
                inactive += 1
        if inactive:
            insights.append(
                insight_row(
                    tenant,
                    "inactive_learners",
                    "warning",
                    "Learners with no recent activity",
                    f"{inactive} learners have no activity for {inactivity_days} days. {SUGGESTION}",
                )
            )
        pairs = enrolled[tenant]
        if pairs:
            done = len(pairs & completed[tenant])
            rate = done / len(pairs)
            if rate < cutoff:
                insights.append(
                    insight_row(
                        tenant,
                        "completion_below_cutoff",
                        "warning",
                        "Completion rate is below the cutoff",
                        f"Completion rate is {rate:.0%} across {len(pairs)} enrollments. {SUGGESTION}",
                    )
                )
        if ending[tenant]:
            insights.append(
                insight_row(
                    tenant,
                    "subscription_ending",
                    "info",
                    "Paid subscriptions ending soon",
                    f"{ending[tenant]} paid subscriptions end within {ending_days} days. {SUGGESTION}",
                )
            )
    return insights


def insight_row(tenant: str, key: str, severity: str, title: str, body: str) -> dict:
    return {
        "tenant_id": tenant,
        "insight_key": key,
        "severity": severity,
        "title": title,
        "body": body,
    }
