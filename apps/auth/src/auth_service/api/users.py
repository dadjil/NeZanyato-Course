import uuid

from fastapi import APIRouter, Query, status
from nezanyato_common.security import Role

from auth_service import service
from auth_service.api.deps import AdminUserDep, SessionDep, SettingsDep
from auth_service.schemas import (
    CreateUserRequest,
    UpdateUserRequest,
    UserPage,
    UserRead,
)


def build_users_router() -> APIRouter:
    router = APIRouter(prefix="/users", tags=["users"])

    @router.get("", response_model=UserPage)
    async def list_users(
        actor: AdminUserDep,
        session: SessionDep,
        query: str | None = None,
        role: Role | None = None,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> UserPage:
        users, total = await service.list_users(
            session,
            query=query,
            role=role,
            limit=limit,
            offset=offset,
        )
        return UserPage(
            items=[UserRead.model_validate(user) for user in users],
            total=total,
            limit=limit,
            offset=offset,
        )

    @router.post("", response_model=UserRead, status_code=status.HTTP_201_CREATED)
    async def create_user(
        payload: CreateUserRequest,
        actor: AdminUserDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> UserRead:
        user = await service.create_user_as_admin(
            session,
            settings,
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            role=payload.role,
        )
        return UserRead.model_validate(user)

    @router.get("/{user_id}", response_model=UserRead)
    async def get_user(
        user_id: uuid.UUID,
        actor: AdminUserDep,
        session: SessionDep,
    ) -> UserRead:
        user = await service.get_user(session, user_id)
        return UserRead.model_validate(user)

    @router.patch("/{user_id}", response_model=UserRead)
    async def update_user(
        user_id: uuid.UUID,
        payload: UpdateUserRequest,
        actor: AdminUserDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> UserRead:
        user = await service.update_user(
            session,
            settings,
            actor_id=actor.id,
            user_id=user_id,
            role=payload.role,
            is_active=payload.is_active,
        )
        return UserRead.model_validate(user)

    return router
