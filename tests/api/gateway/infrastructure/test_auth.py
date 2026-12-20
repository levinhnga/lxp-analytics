import anyio
import certifi
import pytest

from api.gateway.domain.errors import IdentityUnavailable
from api.gateway.infrastructure.identity import SqlTenantLookup
from api.gateway.infrastructure.token import JwtTokenVerifier
from tests.api.gateway.helpers import ISSUER, KEY, token
from tests.conftest import TENANT, USER

CONNECTION = "Server=sql.test,1433;Database=LXP;User ID=reader;Password=secret"


def test_sql_lookup_uses_validated_tls_and_parameterized_user_id(monkeypatch):
    class Cursor:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def execute(self, query, params):
            assert params == (USER,)
            assert "dbo.AspNetUsers" in query
            assert "dbo.AspNetUserRoles" in query
            assert "dbo.AspNetRoles" in query
            assert "IsActive = 1" in query and "IsDelete = 0" in query
            assert "IsAnonymous = 0" in query and "LockoutEnd" in query
            assert "'SUPER_ADMIN', 'ADMIN', 'MANAGER'" in query

        def fetchone(self):
            return (TENANT,)

    class Connection:
        closed = False

        def cursor(self):
            return Cursor()

        def close(self):
            self.closed = True

    connection = Connection()

    def connect(**kwargs):
        assert kwargs["cafile"] == certifi.where()
        assert kwargs["validate_host"] is True
        assert kwargs["readonly"] is True
        return connection

    monkeypatch.setattr("api.gateway.infrastructure.identity.pytds.connect", connect)
    assert anyio.run(SqlTenantLookup(CONNECTION).find_tenant, USER) == TENANT
    assert connection.closed


def test_invalid_identity_table_selection_is_rejected():
    with pytest.raises(ValueError, match="LXP_IDENTITY_TABLES"):
        SqlTenantLookup(CONNECTION, "other")


def test_primarysid_short_claim_is_accepted():
    assert JwtTokenVerifier(KEY, ISSUER).verify(
        token(**{"primarysid": USER, "http://schemas.microsoft.com/ws/2008/06/identity/claims/primarysid": None})
    ) == USER


def test_database_failure_is_translated(monkeypatch):
    def connect(**kwargs):
        raise OSError("connection failed")

    monkeypatch.setattr("api.gateway.infrastructure.identity.pytds.connect", connect)
    with pytest.raises(IdentityUnavailable):
        anyio.run(SqlTenantLookup(CONNECTION).find_tenant, USER)
