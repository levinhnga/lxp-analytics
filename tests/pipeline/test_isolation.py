import pytest

from pipeline.isolation import IsolationError, validate_batch
from tests.conftest import OTHER, TENANT, USER


def test_cross_tenant_keys_fail_isolation():
    with pytest.raises(IsolationError):
        validate_batch(
            [
                {"user_id": USER, "tenant_id": TENANT},
                {"user_id": USER, "tenant_id": OTHER},
            ],
            ("user_id",),
        )


def test_duplicate_keys_in_one_tenant_are_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        validate_batch(
            [
                {"user_id": USER, "tenant_id": TENANT},
                {"user_id": USER, "tenant_id": TENANT},
            ],
            ("user_id",),
        )
