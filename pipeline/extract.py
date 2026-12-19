from __future__ import annotations

from pipeline.extracted import Extracted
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
from pipeline.sqlserver import connect_lxp, fetch

__all__ = ["connect_lxp", "extract_all", "fetch"]


def extract_all(connection) -> Extracted:
    return Extracted(
        tenants=fetch(connection, TENANTS_SQL),
        users=fetch(connection, USERS_SQL),
        courses=fetch(connection, COURSES_SQL),
        activities=fetch(connection, ACTIVITIES_SQL),
        enrollments=fetch(connection, ENROLLMENTS_SQL),
        completions=fetch(connection, COMPLETIONS_SQL),
        attempts=fetch(connection, ATTEMPTS_SQL),
        submissions=fetch(connection, SUBMISSIONS_SQL),
        project_submissions=fetch(connection, PROJECT_SUBMISSIONS_SQL),
        interviews=fetch(connection, INTERVIEWS_SQL),
        subscriptions=fetch(connection, SUBSCRIPTIONS_SQL),
        recipients=fetch(connection, RECIPIENTS_SQL),
        automations=fetch(connection, AUTOMATIONS_SQL),
        prompt_counts=fetch(connection, PROMPT_COUNTS_SQL),
        user_ai_usage=fetch(connection, USER_AI_SQL),
        tenant_ai_usage=fetch(connection, TENANT_AI_SQL),
    )
