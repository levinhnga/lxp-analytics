import pytest

from shared.http.auth import authorize, tenant_for_key
from tests.conftest import OTHER, TENANT


def test_authorize_requires_a_matching_tenant_key(settings):
    assert authorize(settings, TENANT, "top-secret") == TENANT
    with pytest.raises(PermissionError, match="tenant-required"):
        authorize(settings, None, "top-secret")
    with pytest.raises(PermissionError, match="key-tenant-mismatch"):
        authorize(settings, OTHER, "top-secret")


def test_tenant_for_key_returns_the_mapped_tenant():
    assert tenant_for_key({"top-secret": TENANT}, "top-secret") == TENANT
    assert tenant_for_key({"top-secret": TENANT}, "other") is None
