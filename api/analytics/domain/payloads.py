from __future__ import annotations

from datetime import datetime


def country_payload(rows: list[dict]) -> dict:
    countries = [
        {"region": row["region"], "country": row["country"], "userCount": int(row["user_count"])}
        for row in rows
    ]
    return {"totalUsers": sum(item["userCount"] for item in countries), "countries": countries}


def activity_payload(rows: list[dict]) -> dict:
    return {
        "rows": [
            {
                "sourceId": row["source_id"],
                "activityKind": row["activity_kind"],
                "userId": row["user_id"],
                "courseId": row["course_id"],
                "lessonId": row["lesson_id"],
                "occurredAt": _iso(row["occurred_at"]),
                "passed": row["passed"],
                "runtimeMs": row["runtime_ms"],
            }
            for row in rows
        ]
    }


def subscription_payload(rows: list[dict]) -> dict:
    return {
        "rows": [
            {
                "subscriptionId": row["subscription_id"],
                "userId": row["user_id"],
                "packageName": row["package_name"],
                "isPaid": row["is_paid"],
                "isActive": row["is_active"],
                "startDate": _iso(row["start_date"]),
                "endDate": _iso(row["end_date"]),
                "cancelledAt": _iso(row["cancelled_at"]),
            }
            for row in rows
        ]
    }


def delivery_payload(rows: list[dict]) -> dict:
    return {
        "rows": [
            {
                "deliveryId": row["delivery_id"],
                "campaignId": row.get("campaign_id"),
                "status": row["status"],
                "sentAt": _iso(row["sent_at"]),
                "openedAt": _iso(row["opened_at"]),
                "clickedAt": _iso(row["clicked_at"]),
            }
            for row in rows
        ]
    }


def prompt_usage_payload(rows: list[dict]) -> dict:
    items = [
        {
            "promptSectionId": row["prompt_section_id"],
            "requestCount": int(row["request_count"]),
        }
        for row in rows
    ]
    return {
        "totalRequests": sum(item["requestCount"] for item in items),
        "rows": items,
    }


def _iso(value):
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value)
