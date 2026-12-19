from __future__ import annotations

from dataclasses import dataclass

from pipeline.queries import (
    ACTIVITIES_SQL,
    ATTEMPTS_SQL,
    AUTOMATIONS_SQL,
    COMPLETIONS_SQL,
    COURSES_SQL,
    ENROLLMENTS_SQL,
    INTERVIEWS_SQL,
    PROJECT_SUBMISSIONS_SQL,
    PROMPT_COUNTS_SQL,
    RECIPIENTS_SQL,
    SUBMISSIONS_SQL,
    SUBSCRIPTIONS_SQL,
    TENANT_AI_SQL,
    TENANTS_SQL,
    USER_AI_SQL,
    USERS_SQL,
)

INCREMENTAL_TABLES = frozenset({"learning_activity"})


@dataclass(frozen=True)
class Source:
    name: str
    statement: str
    keys: tuple[str, ...]
    table: str
    incremental: bool = False


SOURCES: tuple[Source, ...] = (
    Source("tenants", TENANTS_SQL, ("tenant_id",), "tenants"),
    Source("users", USERS_SQL, ("user_id",), "users"),
    Source("courses", COURSES_SQL, ("course_id",), "courses"),
    Source("activities", ACTIVITIES_SQL, ("activity_id",), "activities"),
    Source("enrollments", ENROLLMENTS_SQL, ("enrollment_id",), "enrollments"),
    Source("completions", COMPLETIONS_SQL, ("completion_id",), "completions"),
    Source("attempts", ATTEMPTS_SQL, ("attempt_id",), "learning_activity", True),
    Source("submissions", SUBMISSIONS_SQL, ("submission_id",), "learning_activity", True),
    Source("project_submissions", PROJECT_SUBMISSIONS_SQL, ("submission_id",), "learning_activity", True),
    Source("interviews", INTERVIEWS_SQL, ("attempt_id",), "learning_activity", True),
    Source("subscriptions", SUBSCRIPTIONS_SQL, ("subscription_id",), "subscriptions"),
    Source("recipients", RECIPIENTS_SQL, ("recipient_id",), "marketing_delivery"),
    Source("automations", AUTOMATIONS_SQL, ("delivery_id",), "marketing_delivery"),
    Source("prompt_counts", PROMPT_COUNTS_SQL, ("user_id", "prompt_section_id"), "ai_usage"),
    Source("user_ai_usage", USER_AI_SQL, ("user_id",), "ai_usage"),
    Source("tenant_ai_usage", TENANT_AI_SQL, ("tenant_id",), "ai_usage"),
)

SOURCES_BY_NAME = {source.name: source for source in SOURCES}
