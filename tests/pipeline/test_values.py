from datetime import datetime, timezone

from pipeline.values import as_bool, as_dt, as_uuid, tenant_id, text
from tests.conftest import TENANT, USER


def test_value_helpers_normalize_ids_and_flags():
    assert as_uuid(USER) == USER
    assert tenant_id({"tenant_id": TENANT}) == TENANT
    assert text("  Vietnam  ") == "Vietnam"
    assert as_bool(1) is True
    naive = datetime(2026, 12, 19)
    assert as_dt(naive) == naive.replace(tzinfo=timezone.utc)
