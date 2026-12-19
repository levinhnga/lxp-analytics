from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import UUID

from simzy_data.isolation import validate_batch
from simzy_data.tables import TABLES_BY_NAME, assert_safe_records
from simzy_data.timezone_location import resolve

RECIPIENT_STATUS = {
    1: "queued",
    2: "sent",
    3: "failed",
    4: "suppressed",
    5: "opened",
    6: "clicked",
    7: "unsubscribed",
}


@dataclass
class Extracted:
    tenants: list[dict] = field(default_factory=list)
    users: list[dict] = field(default_factory=list)
    courses: list[dict] = field(default_factory=list)
    activities: list[dict] = field(default_factory=list)
    enrollments: list[dict] = field(default_factory=list)
    completions: list[dict] = field(default_factory=list)
    attempts: list[dict] = field(default_factory=list)
    submissions: list[dict] = field(default_factory=list)
    project_submissions: list[dict] = field(default_factory=list)
    interviews: list[dict] = field(default_factory=list)
    subscriptions: list[dict] = field(default_factory=list)
    recipients: list[dict] = field(default_factory=list)
    automations: list[dict] = field(default_factory=list)
    prompt_counts: list[dict] = field(default_factory=list)
    user_ai_usage: list[dict] = field(default_factory=list)
    tenant_ai_usage: list[dict] = field(default_factory=list)


def transform_all(extracted: Extracted, extracted_at: datetime) -> dict[str, list[dict]]:
    extracted_at = as_dt(extracted_at)
    frames = {
        "tenants": _tenants(extracted.tenants, extracted_at),
        "users": _users(extracted.users, extracted_at),
        "courses": _courses(extracted.courses, extracted_at),
        "activities": _activities(extracted.activities, extracted_at),
        "enrollments": _enrollments(extracted.enrollments, extracted_at),
        "completions": _completions(extracted.completions, extracted_at),
        "learning_activity": _activity(extracted, extracted_at),
        "subscriptions": _subscriptions(extracted.subscriptions, extracted_at),
        "marketing_delivery": _deliveries(extracted, extracted_at),
        "ai_usage": _usage(extracted, extracted_at),
    }
    for name, records in frames.items():
        assert_safe_records(records)
        validate_batch(records, TABLES_BY_NAME[name].key)
    return frames


def _tenants(rows: list[dict], extracted_at: datetime) -> list[dict]:
    records = []
    for row in rows:
        tenant_id = _tenant(row)
        if tenant_id is None:
            continue
        records.append(
            {
                "tenant_id": tenant_id,
                "name": _text(row.get("name")) or tenant_id,
                "slug": _text(row.get("slug")) or "tenant",
                "status": as_int(row.get("status")) or 0,
                "extracted_at": extracted_at,
            }
        )
    return records


def _users(rows: list[dict], extracted_at: datetime) -> list[dict]:
    records = []
    for row in rows:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("user_id") is None:
            continue
        region, country = resolve(row.get("time_zone"))
        records.append(
            {
                "tenant_id": tenant_id,
                "user_id": as_uuid(row["user_id"]),
                "time_zone": _text(row.get("time_zone")),
                "region": region,
                "country": country,
                "is_active": as_bool(row.get("is_active")),
                "is_deleted": as_bool(row.get("is_deleted")),
                "is_anonymous": as_bool(row.get("is_anonymous")),
                "created_at": as_dt(row.get("created_at")),
                "last_login_at": as_dt(row.get("last_login_at")),
                "extracted_at": extracted_at,
            }
        )
    return records


def _courses(rows: list[dict], extracted_at: datetime) -> list[dict]:
    records = []
    for row in rows:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("course_id") is None:
            continue
        records.append(
            {
                "tenant_id": tenant_id,
                "course_id": as_int(row["course_id"]),
                "name": _text(row.get("name")),
                "is_active": as_bool(row.get("is_active")),
                "is_deleted": as_bool(row.get("is_deleted")),
                "course_type": as_int(row.get("course_type")),
                "extracted_at": extracted_at,
            }
        )
    return records


def _activities(rows: list[dict], extracted_at: datetime) -> list[dict]:
    records = []
    for row in rows:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("activity_id") is None:
            continue
        records.append(
            {
                "tenant_id": tenant_id,
                "activity_id": as_int(row["activity_id"]),
                "course_id": as_int(row.get("course_id")),
                "lesson_id": as_int(row.get("lesson_id")),
                "activity_type": as_int(row.get("activity_type")),
                "extracted_at": extracted_at,
            }
        )
    return records


def _enrollments(rows: list[dict], extracted_at: datetime) -> list[dict]:
    records = []
    for row in rows:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("enrollment_id") is None or row.get("user_id") is None:
            continue
        records.append(
            {
                "tenant_id": tenant_id,
                "enrollment_id": as_int(row["enrollment_id"]),
                "user_id": as_uuid(row["user_id"]),
                "course_id": as_int(row["course_id"]),
                "status": as_int(row.get("status")) or 0,
                "registered_at": as_dt(row.get("registered_at")),
                "last_active_at": as_dt(row.get("last_active_at")),
                "extracted_at": extracted_at,
            }
        )
    return records


def _completions(rows: list[dict], extracted_at: datetime) -> list[dict]:
    records = []
    for row in rows:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("completion_id") is None or row.get("user_id") is None:
            continue
        records.append(
            {
                "tenant_id": tenant_id,
                "completion_id": as_int(row["completion_id"]),
                "user_id": as_uuid(row["user_id"]),
                "course_id": as_int(row["course_id"]),
                "completed_at": as_dt(row.get("completed_at")),
                "extracted_at": extracted_at,
            }
        )
    return records


def _activity(extracted: Extracted, extracted_at: datetime) -> list[dict]:
    records: list[dict] = []
    for row in extracted.attempts:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("attempt_id") is None or row.get("user_id") is None:
            continue
        records.append(
            _fact(
                tenant_id,
                f"attempt:{as_int(row['attempt_id'])}",
                "attempt",
                as_uuid(row["user_id"]),
                as_int(row.get("course_id")),
                as_int(row.get("lesson_id")),
                as_dt(row.get("occurred_at")),
                as_bool(row.get("is_correct")),
                None,
                extracted_at,
            )
        )
    for row in extracted.submissions:
        records.extend(_submission_facts(row, "submission", extracted_at))
    for row in extracted.project_submissions:
        records.extend(_submission_facts(row, "project_submission", extracted_at))
    for row in extracted.interviews:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("attempt_id") is None or row.get("user_id") is None:
            continue
        passed = None if row.get("is_correct") is None else as_bool(row.get("is_correct"))
        records.append(
            _fact(
                tenant_id,
                f"interview:{as_int(row['attempt_id'])}",
                "interview",
                as_uuid(row["user_id"]),
                None,
                None,
                as_dt(row.get("occurred_at")),
                passed,
                None,
                extracted_at,
            )
        )
    return records


def _submission_facts(row: dict, kind: str, extracted_at: datetime) -> list[dict]:
    tenant_id = _tenant(row)
    id_name = "submission_id"
    if tenant_id is None or row.get(id_name) is None or row.get("user_id") is None:
        return []
    course_id = None
    passed = None if row.get("result_type") is None else as_int(row.get("result_type")) == 1
    return [
        _fact(
            tenant_id,
            f"{kind}:{as_int(row[id_name])}",
            kind,
            as_uuid(row["user_id"]),
            course_id,
            None,
            as_dt(row.get("occurred_at")),
            passed,
            as_int(row.get("runtime_ms")),
            extracted_at,
        )
    ]


def _fact(tenant_id, source_id, kind, user_id, course_id, lesson_id, occurred_at, passed, runtime_ms, extracted_at):
    return {
        "tenant_id": tenant_id,
        "source_id": source_id,
        "activity_kind": kind,
        "user_id": user_id,
        "course_id": course_id,
        "lesson_id": lesson_id,
        "occurred_at": occurred_at,
        "passed": passed,
        "runtime_ms": runtime_ms,
        "extracted_at": extracted_at,
    }


def _subscriptions(rows: list[dict], extracted_at: datetime) -> list[dict]:
    records = []
    for row in rows:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("subscription_id") is None or row.get("user_id") is None:
            continue
        price = as_float(row.get("price"))
        records.append(
            {
                "tenant_id": tenant_id,
                "subscription_id": as_int(row["subscription_id"]),
                "user_id": as_uuid(row["user_id"]),
                "package_id": as_int(row.get("package_id")),
                "package_name": _text(row.get("package_name")),
                "price": price,
                "is_paid": price is not None and price > 0,
                "is_active": as_bool(row.get("is_active")),
                "start_date": as_dt(row.get("start_date")),
                "end_date": as_dt(row.get("end_date")),
                "cancelled_at": as_dt(row.get("cancelled_at")),
                "extracted_at": extracted_at,
            }
        )
    return records


def _deliveries(extracted: Extracted, extracted_at: datetime) -> list[dict]:
    records = []
    for row in extracted.recipients:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("recipient_id") is None:
            continue
        status = RECIPIENT_STATUS.get(as_int(row.get("status")) or 0, "unknown")
        records.append(
            {
                "tenant_id": tenant_id,
                "delivery_id": f"recipient:{as_int(row['recipient_id'])}",
                "user_id": as_uuid(row["user_id"]) if row.get("user_id") else None,
                "campaign_id": as_int(row.get("campaign_id")),
                "automation_id": as_int(row.get("automation_id")),
                "status": status,
                "sent_at": as_dt(row.get("sent_at")),
                "opened_at": as_dt(row.get("opened_at")),
                "clicked_at": as_dt(row.get("clicked_at")),
                "extracted_at": extracted_at,
            }
        )
    for row in extracted.automations:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("delivery_id") is None:
            continue
        records.append(
            {
                "tenant_id": tenant_id,
                "delivery_id": f"automation:{as_int(row['delivery_id'])}",
                "user_id": as_uuid(row["user_id"]) if row.get("user_id") else None,
                "campaign_id": None,
                "automation_id": as_int(row.get("automation_id")),
                "status": "sent",
                "sent_at": as_dt(row.get("sent_at")),
                "opened_at": None,
                "clicked_at": None,
                "extracted_at": extracted_at,
            }
        )
    return records


def _usage(extracted: Extracted, extracted_at: datetime) -> list[dict]:
    records = []
    for row in extracted.prompt_counts:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("user_id") is None:
            continue
        user_id = as_uuid(row["user_id"])
        section = as_int(row.get("prompt_section_id")) or 0
        records.append(
            _usage_row(
                tenant_id,
                f"prompt:{user_id}:{section}",
                user_id,
                section,
                "prompt_log",
                as_int(row.get("request_count")) or 0,
                None,
                None,
                extracted_at,
            )
        )
    for row in extracted.user_ai_usage:
        tenant_id = _tenant(row)
        if tenant_id is None or row.get("user_id") is None:
            continue
        user_id = as_uuid(row["user_id"])
        records.append(
            _usage_row(
                tenant_id,
                f"user:{user_id}",
                user_id,
                0,
                "user_counter",
                as_int(row.get("monthly_request_count")) or 0,
                as_int(row.get("daily_request_count")),
                as_int(row.get("monthly_request_count")),
                extracted_at,
            )
        )
    for row in extracted.tenant_ai_usage:
        tenant_id = _tenant(row)
        if tenant_id is None:
            continue
        records.append(
            _usage_row(
                tenant_id,
                f"tenant:{tenant_id}",
                None,
                0,
                "tenant_counter",
                as_int(row.get("monthly_request_count")) or 0,
                as_int(row.get("daily_request_count")),
                as_int(row.get("monthly_request_count")),
                extracted_at,
            )
        )
    return records


def _usage_row(tenant_id, usage_key, user_id, section, scope, request_count, daily, monthly, extracted_at):
    return {
        "tenant_id": tenant_id,
        "usage_key": usage_key,
        "user_id": user_id,
        "prompt_section_id": section,
        "usage_scope": scope,
        "request_count": request_count,
        "daily_request_count": daily,
        "monthly_request_count": monthly,
        "extracted_at": extracted_at,
    }


def _tenant(row: dict) -> str | None:
    if row.get("tenant_id") is None:
        return None
    return as_uuid(row["tenant_id"])


def _text(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None


def as_uuid(value) -> str:
    return str(UUID(str(value))).lower()


def as_int(value):
    if value is None or value == "":
        return None
    return int(value)


def as_float(value):
    if value is None or value == "":
        return None
    return float(value)


def as_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return bool(int(value))


def as_dt(value):
    if value is None or value == "":
        return None
    if not isinstance(value, datetime):
        raise TypeError("expected a datetime")
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
