from tests.conftest import TENANT, USER
from worker.outbox import outbox_jobs, parse_course_completed, parse_judge


def test_outbox_waits_for_the_first_batch():
    row = {
        "id": 4,
        "tenant_id": TENANT,
        "event_type": "course_completed",
        "aggregate_type": "UserCourseCompletion",
        "aggregate_id": f"{USER}|10",
    }
    assert outbox_jobs([row], False) == []
    job = outbox_jobs([row], True)[0]
    assert parse_course_completed(job["aggregate_id"]) == (USER, 10)
    assert parse_judge(f"{USER}|15|2026-12-19T00:00:00.0000000Z") == (USER, 15)
