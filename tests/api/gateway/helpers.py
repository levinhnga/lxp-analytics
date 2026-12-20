from datetime import datetime, timedelta, timezone

import jwt

from api.gateway.infrastructure.token import PRIMARY_SID
from tests.conftest import USER

KEY = "test-signing-key-that-is-at-least-32-bytes"
ISSUER = "https://lxp.test"


def token(**overrides):
    claims = {
        PRIMARY_SID: USER,
        "iss": ISSUER,
        "aud": ISSUER,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5),
        **overrides,
    }
    return jwt.encode(claims, KEY, algorithm="HS256")
