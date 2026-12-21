from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TableSpec:
    name: str
    key: tuple[str, ...]
    columns: tuple[str, ...]


TABLES: tuple[TableSpec, ...] = (
    TableSpec("tenants", ("tenant_id",), ("tenant_id", "name", "slug", "status", "extracted_at")),
    TableSpec(
        "users",
        ("user_id",),
        (
            "tenant_id",
            "user_id",
            "time_zone",
            "region",
            "country",
            "is_active",
            "is_deleted",
            "is_anonymous",
            "created_at",
            "last_login_at",
            "extracted_at",
        ),
    ),
    TableSpec(
        "courses",
        ("course_id",),
        ("tenant_id", "course_id", "name", "is_active", "is_deleted", "course_type", "extracted_at", "created_at"),
    ),
    TableSpec(
        "activities",
        ("activity_id",),
        ("tenant_id", "activity_id", "course_id", "lesson_id", "activity_type", "extracted_at"),
    ),
    TableSpec(
        "enrollments",
        ("enrollment_id",),
        (
            "tenant_id",
            "enrollment_id",
            "user_id",
            "course_id",
            "status",
            "registered_at",
            "last_active_at",
            "extracted_at",
        ),
    ),
    TableSpec(
        "completions",
        ("completion_id",),
        ("tenant_id", "completion_id", "user_id", "course_id", "completed_at", "extracted_at"),
    ),
    TableSpec(
        "learning_activity",
        ("source_id",),
        (
            "tenant_id",
            "source_id",
            "activity_kind",
            "user_id",
            "course_id",
            "lesson_id",
            "occurred_at",
            "passed",
            "runtime_ms",
            "extracted_at",
        ),
    ),
    TableSpec(
        "subscriptions",
        ("subscription_id",),
        (
            "tenant_id",
            "subscription_id",
            "user_id",
            "package_id",
            "package_name",
            "price",
            "is_paid",
            "is_active",
            "start_date",
            "end_date",
            "cancelled_at",
            "extracted_at",
        ),
    ),
    TableSpec(
        "marketing_delivery",
        ("delivery_id",),
        (
            "tenant_id",
            "delivery_id",
            "user_id",
            "campaign_id",
            "automation_id",
            "status",
            "sent_at",
            "opened_at",
            "clicked_at",
            "extracted_at",
        ),
    ),
    TableSpec(
        "ai_usage",
        ("usage_key",),
        (
            "tenant_id",
            "usage_key",
            "user_id",
            "prompt_section_id",
            "usage_scope",
            "request_count",
            "daily_request_count",
            "monthly_request_count",
            "extracted_at",
        ),
    ),
)

TABLES_BY_NAME = {spec.name: spec for spec in TABLES}

FORBIDDEN_COLUMNS = frozenset(
    {
        "email",
        "phonenumber",
        "passwordhash",
        "sourcecode",
        "output",
        "answercontent",
        "userprompt",
        "systemprompt",
        "response",
        "cardnumber",
        "otp",
        "cvbody",
        "chatbody",
        "trackingtoken",
        "renderedsubject",
        "textanswer",
        "aifeedbackjson",
        "voicerecordingpath",
        "additionaldata",
        "fullname",
        "securitystamp",
    }
)


def assert_safe_records(records: list[dict]) -> None:
    for record in records:
        bad = FORBIDDEN_COLUMNS.intersection(str(key).lower() for key in record)
        if bad:
            raise ValueError("refusing sensitive columns")
