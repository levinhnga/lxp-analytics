from uuid import UUID

import jwt

from api.gateway.domain.errors import InvalidToken

PRIMARY_SID = "http://schemas.microsoft.com/ws/2008/06/identity/claims/primarysid"


class JwtTokenVerifier:
    def __init__(self, signing_key: str, issuer: str):
        self.signing_key = signing_key
        self.issuer = issuer

    def verify(self, token: str) -> str:
        try:
            claims = jwt.decode(
                token,
                self.signing_key,
                algorithms=["HS256"],
                issuer=self.issuer,
                audience=self.issuer,
                options={"require": ["exp", "iss", "aud"]},
            )
            raw_id = claims.get(PRIMARY_SID) or claims.get("primarysid")
            user_id = UUID(raw_id)
            if not user_id.int:
                raise ValueError("empty user ID")
            return str(user_id)
        except (jwt.InvalidTokenError, TypeError, ValueError, AttributeError) as exc:
            raise InvalidToken() from exc
