from typing import Annotated, cast

from fastapi import Depends, Request
from nezanyato_common.db import get_session
from nezanyato_common.security import (
    CurrentUser,
    Role,
    get_current_user,
    require_csrf,
    require_roles,
)
from sqlalchemy.ext.asyncio import AsyncSession

from notification_service.config import Settings

SessionDep = Annotated[AsyncSession, Depends(get_session)]
CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
AdminUserDep = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]
CsrfDep = Annotated[None, Depends(require_csrf)]


def get_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


SettingsDep = Annotated[Settings, Depends(get_settings)]
