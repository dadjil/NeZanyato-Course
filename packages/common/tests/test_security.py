import uuid
from datetime import UTC, datetime, timedelta

import pytest
from nezanyato_common.security import Role
from nezanyato_common.security.csrf import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    generate_csrf_token,
    require_csrf,
    set_csrf_cookie,
)
from nezanyato_common.security.tokens import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
)
from nezanyato_common.web.errors import ForbiddenError
from starlette.requests import Request
from starlette.responses import Response

SECRET = "test-only-jwt-secret-with-at-least-32-characters"
ISSUER = "nezanyato-auth"


def make_request(
    method: str, *, csrf_cookie: str | None = None, csrf_header: str | None = None
) -> Request:
    headers: list[tuple[bytes, bytes]] = []
    if csrf_cookie:
        headers.append((b"cookie", f"{CSRF_COOKIE_NAME}={csrf_cookie}".encode()))
    if csrf_header:
        headers.append((CSRF_HEADER_NAME.lower().encode(), csrf_header.encode()))
    scope = {
        "type": "http",
        "method": method,
        "path": "/",
        "query_string": b"",
        "headers": headers,
        "scheme": "http",
        "server": ("testserver", 80),
        "client": ("testclient", 1234),
    }
    return Request(scope)


def test_access_token_roundtrip() -> None:
    user_id = uuid.uuid4()
    token, claims = create_access_token(
        user_id=user_id,
        role=Role.TEACHER,
        secret=SECRET,
        issuer=ISSUER,
        ttl_seconds=900,
    )

    decoded = decode_access_token(token, secret=SECRET, issuer=ISSUER)

    assert decoded.sub == user_id
    assert decoded.role is Role.TEACHER
    assert decoded.iss == ISSUER
    assert decoded.exp > decoded.iat
    assert claims.jti == decoded.jti


def test_access_token_rejects_wrong_secret() -> None:
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        role=Role.STUDENT,
        secret=SECRET,
        issuer=ISSUER,
        ttl_seconds=900,
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret="another-secret-with-at-least-32-chars", issuer=ISSUER)


def test_access_token_rejects_wrong_issuer() -> None:
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        role=Role.STUDENT,
        secret=SECRET,
        issuer=ISSUER,
        ttl_seconds=900,
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret=SECRET, issuer="another-issuer")


def test_access_token_rejects_expiry() -> None:
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        role=Role.STUDENT,
        secret=SECRET,
        issuer=ISSUER,
        ttl_seconds=60,
        now=datetime.now(UTC) - timedelta(hours=1),
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token, secret=SECRET, issuer=ISSUER)


def test_access_token_rejects_tampering() -> None:
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        role=Role.STUDENT,
        secret=SECRET,
        issuer=ISSUER,
        ttl_seconds=900,
    )

    with pytest.raises(InvalidTokenError):
        decode_access_token(token + "tampered", secret=SECRET, issuer=ISSUER)


async def test_csrf_allows_safe_methods() -> None:
    await require_csrf(make_request("GET"))


async def test_csrf_requires_matching_header() -> None:
    token = generate_csrf_token()

    with pytest.raises(ForbiddenError):
        await require_csrf(make_request("POST", csrf_cookie=token))

    with pytest.raises(ForbiddenError):
        await require_csrf(make_request("POST", csrf_cookie=token, csrf_header="other"))

    await require_csrf(make_request("POST", csrf_cookie=token, csrf_header=token))


def test_csrf_cookie_is_readable_by_javascript() -> None:
    response = Response()

    set_csrf_cookie(response, "token", secure=False)

    cookie_header = response.headers["set-cookie"]
    assert f"{CSRF_COOKIE_NAME}=token" in cookie_header
    assert "HttpOnly" not in cookie_header
    assert "SameSite=lax" in cookie_header
