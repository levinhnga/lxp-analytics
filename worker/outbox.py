from __future__ import annotations


def outbox_jobs(rows: list[dict], batch_ready: bool) -> list[dict]:
    if not batch_ready:
        return []
    jobs = []
    for row in rows:
        jobs.append(
            {
                "type": "incremental",
                "outbox_id": int(row["id"]),
                "event_type": row["event_type"],
                "aggregate_type": row["aggregate_type"],
                "aggregate_id": row["aggregate_id"],
                "tenant_id": None if row.get("tenant_id") is None else str(row["tenant_id"]),
            }
        )
    return jobs


def parse_course_completed(aggregate_id: str) -> tuple[str, int]:
    user_id, course_id = aggregate_id.split("|", 1)
    return user_id, int(course_id)


def parse_judge(aggregate_id: str) -> tuple[str, int | None]:
    user_id, linked, _started = aggregate_id.split("|", 2)
    return user_id, int(linked) if linked else None
