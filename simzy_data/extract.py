from __future__ import annotations

import re

from simzy_data.transform import Extracted

FORBIDDEN_SQL_TOKENS = (
    "sourcecode",
    "userprompt",
    "systemprompt",
    "answercontent",
    "passwordhash",
    "trackingtoken",
    "renderedsubject",
    "textanswer",
    "aifeedback",
    "voicerecording",
    "phonenumber",
    "creditcard",
    "cvbody",
    "chatbody",
)

TENANTS_SQL = """
SELECT Id AS tenant_id, Name AS name, Slug AS slug, Status AS status
FROM Tenants
WHERE IsDeleted = 0
"""

USERS_SQL = """
SELECT
    Id AS user_id,
    TenantId AS tenant_id,
    TimeZone AS time_zone,
    IsActive AS is_active,
    IsDelete AS is_deleted,
    IsAnonymous AS is_anonymous,
    CreatedDate AS created_at,
    LastLogin AS last_login_at
FROM AppUsers
WHERE TenantId IS NOT NULL
"""

COURSES_SQL = """
SELECT
    c.Id AS course_id,
    c.TenantId AS tenant_id,
    c.IsActive AS is_active,
    c.IsDeleted AS is_deleted,
    c.CourseType AS course_type,
    (
        SELECT TOP 1 ct.Name
        FROM CourseTranslations ct
        WHERE ct.CourseId = c.Id AND ct.Name IS NOT NULL
        ORDER BY ct.LanguageId
    ) AS name
FROM Courses c
WHERE c.TenantId IS NOT NULL
"""

ACTIVITIES_SQL = """
SELECT
    Id AS activity_id,
    TenantId AS tenant_id,
    CourseId AS course_id,
    CourseLessonId AS lesson_id,
    CourseActivityType AS activity_type
FROM CourseActivities
WHERE TenantId IS NOT NULL
"""

ENROLLMENTS_SQL = """
SELECT
    Id AS enrollment_id,
    TenantId AS tenant_id,
    UserId AS user_id,
    CourseId AS course_id,
    ActiveStatus AS status,
    RegistrationDate AS registered_at,
    LastActiveDate AS last_active_at
FROM UserCourses
WHERE TenantId IS NOT NULL
"""

COMPLETIONS_SQL = """
SELECT
    Id AS completion_id,
    TenantId AS tenant_id,
    UserId AS user_id,
    CourseId AS course_id,
    CompletedDate AS completed_at
FROM UserCourseCompletions
WHERE TenantId IS NOT NULL
"""

ATTEMPTS_SQL = """
SELECT
    Id AS attempt_id,
    TenantId AS tenant_id,
    UserId AS user_id,
    CourseId AS course_id,
    CourseLessonId AS lesson_id,
    IsCorrectAnswer AS is_correct,
    CreatedDate AS occurred_at
FROM UserCourseActivityAnswerAttempts
WHERE TenantId IS NOT NULL
"""

SUBMISSIONS_SQL = """
SELECT
    Id AS submission_id,
    TenantId AS tenant_id,
    UserId AS user_id,
    LinkedEntityId AS linked_entity_id,
    SubmissionResultType AS result_type,
    TotalRuntimeMs AS runtime_ms,
    COALESCE(CompletedAt, StartedAt) AS occurred_at
FROM UserGlobalSubmissionLogs
WHERE TenantId IS NOT NULL
"""

PROJECT_SUBMISSIONS_SQL = """
SELECT
    Id AS submission_id,
    TenantId AS tenant_id,
    UserId AS user_id,
    ProjectId AS project_id,
    SubmissionResultType AS result_type,
    TotalRuntimeMs AS runtime_ms,
    COALESCE(CompletedAt, StartedAt) AS occurred_at
FROM UserProjectSubmissionLogs
WHERE TenantId IS NOT NULL
"""

INTERVIEWS_SQL = """
SELECT
    Id AS attempt_id,
    TenantId AS tenant_id,
    UserId AS user_id,
    IsCorrect AS is_correct,
    CreatedDate AS occurred_at
FROM UserInterviewQuestionAttempts
WHERE TenantId IS NOT NULL
"""

SUBSCRIPTIONS_SQL = """
SELECT
    s.Id AS subscription_id,
    s.TenantId AS tenant_id,
    s.UserId AS user_id,
    s.SubscriptionPackageId AS package_id,
    p.Name AS package_name,
    s.IsActive AS is_active,
    s.StartDate AS start_date,
    s.EndDate AS end_date,
    s.CancelledAt AS cancelled_at,
    pr.Price AS price
FROM UserSubscriptions s
LEFT JOIN SubscriptionPackages p ON p.Id = s.SubscriptionPackageId
LEFT JOIN SubscriptionPrices pr ON pr.Id = s.SubscriptionPriceId
WHERE s.TenantId IS NOT NULL
"""

RECIPIENTS_SQL = """
SELECT
    Id AS recipient_id,
    TenantId AS tenant_id,
    CampaignId AS campaign_id,
    AutomationId AS automation_id,
    UserId AS user_id,
    Status AS status,
    SentAt AS sent_at,
    OpenedAt AS opened_at,
    ClickedAt AS clicked_at
FROM CampaignRecipients
WHERE TenantId IS NOT NULL
"""

AUTOMATIONS_SQL = """
SELECT
    Id AS delivery_id,
    TenantId AS tenant_id,
    AutomationId AS automation_id,
    UserId AS user_id,
    SentAt AS sent_at
FROM AutomationDeliveries
WHERE TenantId IS NOT NULL
"""

PROMPT_COUNTS_SQL = """
SELECT
    TenantId AS tenant_id,
    UserId AS user_id,
    PromptSectionId AS prompt_section_id,
    COUNT_BIG(Id) AS request_count
FROM PromptLogs
WHERE TenantId IS NOT NULL
GROUP BY TenantId, UserId, PromptSectionId
"""

USER_AI_SQL = """
SELECT
    TenantId AS tenant_id,
    UserId AS user_id,
    DailyRequestCount AS daily_request_count,
    MonthlyRequestCount AS monthly_request_count
FROM UserAiUsages
WHERE TenantId IS NOT NULL
"""

TENANT_AI_SQL = """
SELECT
    TenantId AS tenant_id,
    DailyRequestCount AS daily_request_count,
    MonthlyRequestCount AS monthly_request_count
FROM TenantAiUsages
WHERE TenantId IS NOT NULL
"""

OUTBOX_SQL = """
SELECT Id AS id, TenantId AS tenant_id, EventType AS event_type,
       AggregateType AS aggregate_type, AggregateId AS aggregate_id
FROM OutboxMessages
WHERE Id > %s
ORDER BY Id
"""

ALL_SQL = (
    TENANTS_SQL,
    USERS_SQL,
    COURSES_SQL,
    ACTIVITIES_SQL,
    ENROLLMENTS_SQL,
    COMPLETIONS_SQL,
    ATTEMPTS_SQL,
    SUBMISSIONS_SQL,
    PROJECT_SUBMISSIONS_SQL,
    INTERVIEWS_SQL,
    SUBSCRIPTIONS_SQL,
    RECIPIENTS_SQL,
    AUTOMATIONS_SQL,
    PROMPT_COUNTS_SQL,
    USER_AI_SQL,
    TENANT_AI_SQL,
    OUTBOX_SQL,
)


def assert_extract_sql_is_safe(statement: str) -> None:
    lowered = statement.lower()
    for token in FORBIDDEN_SQL_TOKENS:
        if token in lowered:
            raise AssertionError(token)
    if re.search(r"\bemail\b", lowered):
        raise AssertionError("email")


def parse_sqlserver(connection: str) -> dict[str, str | int]:
    parts: dict[str, str] = {}
    for segment in connection.split(";"):
        if "=" not in segment:
            continue
        key, value = segment.split("=", 1)
        parts[key.strip().lower()] = value.strip()
    server = parts.get("server") or parts.get("data source")
    if not server:
        raise ValueError("LXP SQL connection is missing a server")
    host, _, port = server.partition(",")
    user = parts.get("user id") or parts.get("uid")
    password = parts.get("password") or parts.get("pwd")
    database = parts.get("database") or parts.get("initial catalog")
    if not user or not password or not database:
        raise ValueError("LXP SQL connection is missing a login or database")
    return {
        "server": host,
        "port": int(port or 1433),
        "user": user,
        "password": password,
        "database": database,
    }


def connect_lxp(connection: str):
    import pymssql

    parsed = parse_sqlserver(connection)
    return pymssql.connect(
        server=parsed["server"],
        port=parsed["port"],
        user=parsed["user"],
        password=parsed["password"],
        database=parsed["database"],
        login_timeout=10,
        timeout=120,
    )


def fetch(connection, statement: str, params: tuple = ()) -> list[dict]:
    with connection.cursor(as_dict=True) as cursor:
        cursor.execute(statement, params)
        return [{str(key).lower(): value for key, value in row.items()} for row in cursor.fetchall()]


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


def extract_course_completed(connection, user_id: str, course_id: int) -> Extracted:
    return Extracted(
        enrollments=fetch(
            connection,
            ENROLLMENTS_SQL + " AND UserId = %s AND CourseId = %s",
            (user_id, course_id),
        ),
        completions=fetch(
            connection,
            COMPLETIONS_SQL + " AND UserId = %s AND CourseId = %s",
            (user_id, course_id),
        ),
    )


def extract_global_judge(connection, user_id: str, linked_entity_id: int | None) -> Extracted:
    return Extracted(
        submissions=fetch(
            connection,
            SUBMISSIONS_SQL + " AND UserId = %s AND (%s IS NULL OR LinkedEntityId = %s)",
            (user_id, linked_entity_id, linked_entity_id),
        )
    )


def extract_project_judge(connection, user_id: str, project_id: int) -> Extracted:
    return Extracted(
        project_submissions=fetch(
            connection,
            PROJECT_SUBMISSIONS_SQL + " AND UserId = %s AND ProjectId = %s",
            (user_id, project_id),
        )
    )
