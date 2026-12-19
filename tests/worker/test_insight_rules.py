from datetime import timedelta

from tests.conftest import NOW, TENANT, USER
from worker.insight_rules import SUGGESTION, build_insights


def test_insight_thresholds_are_suggestions():
    insights = build_insights(
        activity=[{"tenant_id": TENANT, "user_id": USER, "occurred_at": NOW - timedelta(days=20)}],
        enrollments=[{"tenant_id": TENANT, "user_id": USER, "course_id": 1}],
        completions=[],
        subscriptions=[
            {
                "tenant_id": TENANT,
                "is_paid": True,
                "is_active": True,
                "cancelled_at": None,
                "end_date": NOW + timedelta(days=3),
            }
        ],
        now=NOW,
        cutoff=0.4,
        inactivity_days=14,
        ending_days=7,
    )
    keys = {row["insight_key"] for row in insights}
    assert keys == {"inactive_learners", "completion_below_cutoff", "subscription_ending"}
    assert all(SUGGESTION in row["body"] for row in insights)
