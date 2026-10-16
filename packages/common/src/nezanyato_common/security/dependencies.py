import uuid
from collections.abc import Awaitable, Callable
from typing import Protocol, cast

from fastapi import Depends, Request
from pydantic import BaseModel, SecretStr

from nezanyato_common.security.roles import Role
from nezanyato_common.security.tokens import InvalidTokenError, decode_access_token
from nezanyato_common.web.errors import ForbiddenError, UnauthorizedError

ACCESS_TOKEN_COOKIE = "nz_access"  # noqa: S105
AUTHORIZATION_HEADER = "Authorization"


class CurrentUser(BaseModel):
    id: uuid.UUID
    role: Role


class JwtSettings(Protocol):
    jwt_secret: SecretStr
    jwt_issuer: str


def extract_access_token(request: Request) -> str | None:
    cookie_token = request.cookies.get(ACCESS_TOKEN_COOKIE)
    if cookie_token:
        return cookie_token
    header = request.headers.get(AUTHORIZATION_HEADER, "")
    scheme, _, credentials = header.partition(" ")
    if scheme.lower() == "bearer" and credentials:
        return credentials
    return None


async def get_current_user(request: Request) -> CurrentUser:
    settings = cast(JwtSettings, request.app.state.settings)
    token = extract_access_token(request)
    if not token:
        raise UnauthorizedError(
            "Authentication is required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        claims = decode_access_token(
            token,
            secret=settings.jwt_secret.get_secret_value(),
            issuer=settings.jwt_issuer,
        )
    except InvalidTokenError as exc:
        raise UnauthorizedError(
            str(exc),
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return CurrentUser(id=claims.sub, role=claims.role)


def require_roles(*allowed_roles: Role) -> Callable[..., Awaitable[CurrentUser]]:
    async def dependency(
        user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if user.role not in allowed_roles:
            raise ForbiddenError("You do not have permission to perform this action")
        return user

    return dependency
