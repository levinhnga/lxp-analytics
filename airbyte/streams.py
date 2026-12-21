from __future__ import annotations

from pipeline.queries import FORBIDDEN_SQL_TOKENS
from shared.database.sqlserver import identity_users_table

# Only these LXP columns may leave SQL Server. Prompt text, emails, and submission
# source stay in LXP.
STREAMS: tuple[dict, ...] = (
    {"name": "Tenants", "primary_key": ["Id"], "columns": ["Id", "Name", "Slug", "Status", "IsDeleted"]},
    {
        "name": "AppUsers",
        "primary_key": ["Id"],
        "columns": [
            "Id",
            "TenantId",
            "TimeZone",
            "IsActive",
            "IsDelete",
            "IsAnonymous",
            "CreatedDate",
            "LastLogin",
        ],
    },
    {
        "name": "Courses",
        "primary_key": ["Id"],
        "columns": ["Id", "TenantId", "IsActive", "IsDeleted", "CourseType", "CreatedDate"],
    },
    {
        "name": "CourseTranslations",
        "primary_key": ["Id"],
        "columns": ["Id", "CourseId", "LanguageId", "Name"],
    },
    {
        "name": "CourseActivities",
        "primary_key": ["Id"],
        "columns": ["Id", "TenantId", "CourseId", "CourseLessonId", "CourseActivityType"],
    },
    {
        "name": "UserCourses",
        "primary_key": ["Id"],
        "columns": [
            "Id",
            "TenantId",
            "UserId",
            "CourseId",
            "ActiveStatus",
            "RegistrationDate",
            "LastActiveDate",
        ],
    },
    {
        "name": "UserCourseCompletions",
        "primary_key": ["Id"],
        "columns": ["Id", "TenantId", "UserId", "CourseId", "CompletedDate"],
    },
    {
        "name": "UserCourseActivityAnswerAttempts",
        "primary_key": ["Id"],
        "columns": [
            "Id",
            "TenantId",
            "UserId",
            "CourseId",
            "CourseLessonId",
            "IsCorrectAnswer",
            "CreatedDate",
        ],
    },
    {
        "name": "UserGlobalSubmissionLogs",
        "primary_key": ["Id"],
        "columns": [
            "Id",
            "TenantId",
            "UserId",
            "LinkedEntityId",
            "SubmissionResultType",
            "TotalRuntimeMs",
            "CompletedAt",
            "StartedAt",
        ],
    },
    {
        "name": "UserProjectSubmissionLogs",
        "primary_key": ["Id"],
        "columns": [
            "Id",
            "TenantId",
            "UserId",
            "ProjectId",
            "SubmissionResultType",
            "TotalRuntimeMs",
            "CompletedAt",
            "StartedAt",
        ],
    },
    {
        "name": "UserInterviewQuestionAttempts",
        "primary_key": ["Id"],
        "columns": ["Id", "TenantId", "UserId", "IsCorrect", "CreatedDate"],
    },
    {
        "name": "UserSubscriptions",
        "primary_key": ["Id"],
        "columns": [
            "Id",
            "TenantId",
            "UserId",
            "SubscriptionPackageId",
            "SubscriptionPriceId",
            "IsActive",
            "StartDate",
            "EndDate",
            "CancelledAt",
        ],
    },
    {"name": "SubscriptionPackages", "primary_key": ["Id"], "columns": ["Id", "Name"]},
    {"name": "SubscriptionPrices", "primary_key": ["Id"], "columns": ["Id", "Price"]},
    {
        "name": "CampaignRecipients",
        "primary_key": ["Id"],
        "columns": [
            "Id",
            "TenantId",
            "CampaignId",
            "AutomationId",
            "UserId",
            "Status",
            "SentAt",
            "OpenedAt",
            "ClickedAt",
        ],
    },
    {
        "name": "AutomationDeliveries",
        "primary_key": ["Id"],
        "columns": ["Id", "TenantId", "AutomationId", "UserId", "SentAt"],
    },
    {
        "name": "PromptLogs",
        "primary_key": ["Id"],
        "columns": ["Id", "TenantId", "UserId", "PromptSectionId"],
    },
    {
        "name": "UserAiUsages",
        "primary_key": ["Id"],
        "columns": ["Id", "TenantId", "UserId", "DailyRequestCount", "MonthlyRequestCount"],
    },
    {
        "name": "TenantAiUsages",
        "primary_key": ["Id"],
        "columns": ["Id", "TenantId", "DailyRequestCount", "MonthlyRequestCount"],
    },
)


def source_streams(identity_tables: str) -> tuple[dict, ...]:
    users = identity_users_table(identity_tables)
    return tuple({**stream, "name": users} if stream["name"] == "AppUsers" else stream for stream in STREAMS)


def assert_streams_are_safe(streams: tuple[dict, ...] = STREAMS) -> None:
    for stream in streams:
        blob = " ".join(stream["columns"]).lower()
        for token in FORBIDDEN_SQL_TOKENS:
            if token in blob:
                raise AssertionError(f"{stream['name']} selects {token}")
        if "email" in blob:
            raise AssertionError(f"{stream['name']} selects email")
