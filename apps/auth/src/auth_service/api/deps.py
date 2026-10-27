from typing import Annotated, cast

from fastapi import Depends, Request
from nezanyato_common.db import get_session
from nezanyato_common.security import CurrentUser, Role, get_current_user, require_roles
from sqlalchemy.ext.asyncio import AsyncSession

from auth_service.config import Settings

SessionDep = Annotated[AsyncSession, Depends(get_session)]
CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
AdminUserDep = Annotated[CurrentUser, Depends(require_roles(Role.ADMIN))]


def get_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


SettingsDep = Annotated[Settings, Depends(get_settings)]
