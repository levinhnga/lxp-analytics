from api.gateway.infrastructure.token import JwtTokenVerifier
from tests.api.gateway.helpers import ISSUER, KEY, token
from tests.conftest import USER


def test_primarysid_short_claim_is_accepted():
    assert JwtTokenVerifier(KEY, ISSUER).verify(
        token(**{"primarysid": USER, "http://schemas.microsoft.com/ws/2008/06/identity/claims/primarysid": None})
    ) == USER
