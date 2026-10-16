import secrets

from fastapi import Request
from starlette.responses import Response

from nezanyato_common.web.errors import ForbiddenError

CSRF_COOKIE_NAME = "nz_csrf"
CSRF_HEADER_NAME = "X-CSRF-Token"
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
CSRF_COOKIE_MAX_AGE_SECONDS = 7 * 24 * 60 * 60


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def set_csrf_cookie(
    response: Response,
    token: str,
    *,
    secure: bool,
    domain: str | None = None,
) -> None:
    response.set_cookie(
        CSRF_COOKIE_NAME,
        token,
        max_age=CSRF_COOKIE_MAX_AGE_SECONDS,
        httponly=False,
        secure=secure,
        samesite="lax",
        domain=domain,
        path="/",
    )


def clear_csrf_cookie(response: Response, *, secure: bool, domain: str | None = None) -> None:
    response.delete_cookie(
        CSRF_COOKIE_NAME,
        path="/",
        secure=secure,
        samesite="lax",
        domain=domain,
    )


async def require_csrf(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    cookie_token = request.cookies.get(CSRF_COOKIE_NAME)
    header_token = request.headers.get(CSRF_HEADER_NAME)
    if not cookie_token or not header_token:
        raise ForbiddenError("CSRF token is missing", code="csrf_failed")
    if not secrets.compare_digest(cookie_token, header_token):
        raise ForbiddenError("CSRF token is invalid", code="csrf_failed")
