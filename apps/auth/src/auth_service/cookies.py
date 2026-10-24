from fastapi import Response
from nezanyato_common.security import (
    ACCESS_TOKEN_COOKIE,
    clear_csrf_cookie,
    set_csrf_cookie,
)

from auth_service.config import Settings

REFRESH_TOKEN_COOKIE = "nz_refresh"  # noqa: S105
ACCESS_TOKEN_COOKIE_PATH = "/api"  # noqa: S105
REFRESH_TOKEN_COOKIE_PATH = "/api/auth"  # noqa: S105


def set_auth_cookies(
    response: Response,
    settings: Settings,
    *,
    access_token: str,
    refresh_token: str,
    csrf_token: str,
) -> None:
    response.set_cookie(
        ACCESS_TOKEN_COOKIE,
        access_token,
        max_age=settings.access_token_ttl_seconds,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        domain=settings.cookie_domain,
        path=ACCESS_TOKEN_COOKIE_PATH,
    )
    response.set_cookie(
        REFRESH_TOKEN_COOKIE,
        refresh_token,
        max_age=settings.refresh_token_ttl_days * 24 * 60 * 60,
        httponly=True,
        secure=settings.secure_cookies,
        samesite="lax",
        domain=settings.cookie_domain,
        path=REFRESH_TOKEN_COOKIE_PATH,
    )
    set_csrf_cookie(
        response,
        csrf_token,
        secure=settings.secure_cookies,
        domain=settings.cookie_domain,
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(
        ACCESS_TOKEN_COOKIE,
        path=ACCESS_TOKEN_COOKIE_PATH,
        secure=settings.secure_cookies,
        samesite="lax",
        domain=settings.cookie_domain,
    )
    response.delete_cookie(
        REFRESH_TOKEN_COOKIE,
        path=REFRESH_TOKEN_COOKIE_PATH,
        secure=settings.secure_cookies,
        samesite="lax",
        domain=settings.cookie_domain,
    )
    clear_csrf_cookie(
        response,
        secure=settings.secure_cookies,
        domain=settings.cookie_domain,
    )
