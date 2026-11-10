from fastapi import APIRouter, Depends, Request, Response, status
from nezanyato_common.security import generate_csrf_token, require_csrf, set_csrf_cookie
from nezanyato_common.web.errors import UnauthorizedError
from slowapi import Limiter

from auth_service import service
from auth_service.api.deps import CurrentUserDep, SessionDep, SettingsDep
from auth_service.cookies import (
    REFRESH_TOKEN_COOKIE,
    clear_auth_cookies,
    set_auth_cookies,
)
from auth_service.models import User
from auth_service.rate_limit import get_client_ip
from auth_service.schemas import CsrfResponse, LoginRequest, RegisterRequest, UserRead
from auth_service.service import AuthResult


def _authentication_required() -> UnauthorizedError:
    return UnauthorizedError(
        "Authentication is required",
        headers={"WWW-Authenticate": "Bearer"},
    )


def build_auth_router(limiter: Limiter) -> APIRouter:
    router = APIRouter(tags=["auth"])

    @router.get("/csrf", response_model=CsrfResponse)
    @limiter.limit("60/minute")
    async def issue_csrf_token(
        request: Request,
        response: Response,
        settings: SettingsDep,
    ) -> CsrfResponse:
        token = generate_csrf_token()
        set_csrf_cookie(
            response,
            token,
            secure=settings.secure_cookies,
            domain=settings.cookie_domain,
        )
        return CsrfResponse(csrf_token=token)

    @router.post(
        "/register",
        response_model=UserRead,
        status_code=status.HTTP_201_CREATED,
    )
    @limiter.limit("5/minute")
    async def register(
        request: Request,
        response: Response,
        payload: RegisterRequest,
        session: SessionDep,
        settings: SettingsDep,
    ) -> UserRead:
        result = await service.register_user(
            session,
            settings,
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            user_agent=request.headers.get("User-Agent"),
            ip_address=get_client_ip(request),
        )
        set_auth_cookies(
            response,
            settings,
            access_token=result.tokens.access_token,
            refresh_token=result.tokens.refresh_token,
            csrf_token=result.tokens.csrf_token,
        )
        return UserRead.model_validate(result.user)

    @router.post("/login", response_model=UserRead)
    @limiter.limit("10/minute")
    async def login(
        request: Request,
        response: Response,
        payload: LoginRequest,
        session: SessionDep,
        settings: SettingsDep,
    ) -> UserRead:
        result = await service.login_user(
            session,
            settings,
            email=payload.email,
            password=payload.password,
            user_agent=request.headers.get("User-Agent"),
            ip_address=get_client_ip(request),
        )
        set_auth_cookies(
            response,
            settings,
            access_token=result.tokens.access_token,
            refresh_token=result.tokens.refresh_token,
            csrf_token=result.tokens.csrf_token,
        )
        return UserRead.model_validate(result.user)

    @router.post("/refresh", response_model=UserRead)
    @limiter.limit("30/minute")
    async def refresh(
        request: Request,
        response: Response,
        session: SessionDep,
        settings: SettingsDep,
        _: None = Depends(require_csrf),
    ) -> UserRead:
        raw_token = request.cookies.get(REFRESH_TOKEN_COOKIE)
        if not raw_token:
            raise UnauthorizedError(
                "Refresh token is missing",
                code="refresh_token_missing",
            )
        result: AuthResult = await service.rotate_refresh_token(
            session,
            settings,
            raw_token=raw_token,
            user_agent=request.headers.get("User-Agent"),
            ip_address=get_client_ip(request),
        )
        set_auth_cookies(
            response,
            settings,
            access_token=result.tokens.access_token,
            refresh_token=result.tokens.refresh_token,
            csrf_token=result.tokens.csrf_token,
        )
        return UserRead.model_validate(result.user)

    @router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
    @limiter.limit("30/minute")
    async def logout(
        request: Request,
        session: SessionDep,
        settings: SettingsDep,
        all_devices: bool = False,
        _: None = Depends(require_csrf),
    ) -> Response:
        raw_token = request.cookies.get(REFRESH_TOKEN_COOKIE)
        if raw_token:
            await service.revoke_refresh_token(
                session,
                raw_token=raw_token,
                all_devices=all_devices,
            )
        response = Response(status_code=status.HTTP_204_NO_CONTENT)
        clear_auth_cookies(response, settings)
        return response

    @router.get("/me", response_model=UserRead)
    async def me(
        session: SessionDep,
        current_user: CurrentUserDep,
    ) -> UserRead:
        user: User | None = await session.get(User, current_user.id)
        if user is None or not user.is_active:
            raise _authentication_required()
        return UserRead.model_validate(user)

    return router
