from pipeline.extracted import Extracted
from pipeline.transform import transform_all, transform_source
from tests.conftest import NOW, TENANT, USER


def test_transform_drops_sensitive_fields():
    extracted = Extracted(
        users=[
            {
                "user_id": USER,
                "tenant_id": TENANT,
                "time_zone": None,
                "is_active": 1,
                "is_deleted": 0,
                "is_anonymous": 0,
                "email": "person@example.com",
                "sourcecode": "print(1)",
            }
        ],
        submissions=[
            {
                "submission_id": 9,
                "tenant_id": TENANT,
                "user_id": USER,
                "result_type": 1,
                "runtime_ms": 12,
                "occurred_at": NOW,
                "sourcecode": "SECRET",
                "output": "hello",
            }
        ],
    )
    frames = transform_all(extracted, NOW)
    assert frames["users"][0]["country"] == "Vietnam"
    assert "email" not in frames["users"][0]
    assert "SECRET" not in str(frames["learning_activity"][0])
    assert "output" not in frames["learning_activity"][0]


def test_transform_source_maps_one_page():
    records = transform_source(
        "users",
        [
            {
                "user_id": USER,
                "tenant_id": TENANT,
                "time_zone": None,
                "is_active": 1,
                "is_deleted": 0,
                "is_anonymous": 0,
            }
        ],
        NOW,
    )
    assert records[0]["country"] == "Vietnam"
