import uuid
from datetime import UTC, datetime, timedelta
from typing import Literal

import jwt
from pydantic import BaseModel, ValidationError

from nezanyato_common.security.roles import Role

ALGORITHM = "HS256"


class InvalidTokenError(Exception):
    pass


class AccessTokenClaims(BaseModel):
    sub: uuid.UUID
    role: Role
    iss: str
    iat: int
    exp: int
    jti: str
    type: Literal["access"] = "access"


def create_access_token(
    *,
    user_id: uuid.UUID,
    role: Role,
    secret: str,
    issuer: str,
    ttl_seconds: int,
    now: datetime | None = None,
) -> tuple[str, AccessTokenClaims]:
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(seconds=ttl_seconds)
    claims = AccessTokenClaims(
        sub=user_id,
        role=role,
        iss=issuer,
        iat=int(issued_at.timestamp()),
        exp=int(expires_at.timestamp()),
        jti=uuid.uuid4().hex,
    )
    token = jwt.encode(claims.model_dump(mode="json"), secret, algorithm=ALGORITHM)
    return token, claims


def decode_access_token(token: str, *, secret: str, issuer: str) -> AccessTokenClaims:
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[ALGORITHM],
            issuer=issuer,
            options={"require": ["exp", "iat", "sub", "iss"]},
            leeway=5,
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError("Access token is invalid or expired") from exc

    try:
        claims = AccessTokenClaims.model_validate(payload)
    except ValidationError as exc:
        raise InvalidTokenError("Access token payload is invalid") from exc

    if claims.type != "access":
        raise InvalidTokenError("Token type is not access")
    return claims
