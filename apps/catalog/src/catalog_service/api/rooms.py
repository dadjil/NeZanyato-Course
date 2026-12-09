import uuid
from datetime import datetime

from fastapi import APIRouter, Query, Response, status

from catalog_service import service
from catalog_service.api.deps import (
    AdminUserDep,
    CsrfDep,
    CurrentUserDep,
    SessionDep,
    SettingsDep,
)
from catalog_service.schemas import RoomCreate, RoomPage, RoomRead, RoomUpdate


def build_rooms_router() -> APIRouter:
    router = APIRouter(prefix="/rooms", tags=["rooms"])

    @router.get("", response_model=RoomPage)
    async def list_rooms(
        _user: CurrentUserDep,
        session: SessionDep,
        building: str | None = None,
        min_capacity: int | None = Query(default=None, ge=1, le=1000),
        include_inactive: bool = False,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> RoomPage:
        rooms, total = await service.list_rooms(
            session,
            building=building,
            min_capacity=min_capacity,
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )
        return RoomPage(
            items=[RoomRead.model_validate(room) for room in rooms],
            total=total,
            limit=limit,
            offset=offset,
        )

    @router.get("/available", response_model=RoomPage)
    async def list_available_rooms(
        _user: CurrentUserDep,
        session: SessionDep,
        start_at: datetime,
        end_at: datetime,
        building: str | None = None,
        min_capacity: int | None = Query(default=None, ge=1, le=1000),
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> RoomPage:
        rooms, total = await service.list_available_rooms(
            session,
            start_at=start_at,
            end_at=end_at,
            building=building,
            min_capacity=min_capacity,
            limit=limit,
            offset=offset,
        )
        return RoomPage(
            items=[RoomRead.model_validate(room) for room in rooms],
            total=total,
            limit=limit,
            offset=offset,
        )

    @router.post("", response_model=RoomRead, status_code=status.HTTP_201_CREATED)
    async def create_room(
        payload: RoomCreate,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> RoomRead:
        room = await service.create_room(
            session,
            settings,
            building=payload.building,
            name=payload.name,
            floor=payload.floor,
            capacity=payload.capacity,
            equipment=payload.equipment,
        )
        return RoomRead.model_validate(room)

    @router.get("/{room_id}", response_model=RoomRead)
    async def get_room(
        room_id: uuid.UUID,
        _user: CurrentUserDep,
        session: SessionDep,
    ) -> RoomRead:
        room = await service.get_room(session, room_id)
        return RoomRead.model_validate(room)

    @router.patch("/{room_id}", response_model=RoomRead)
    async def update_room(
        room_id: uuid.UUID,
        payload: RoomUpdate,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> RoomRead:
        room = await service.update_room(
            session,
            settings,
            room_id=room_id,
            building=payload.building,
            name=payload.name,
            floor=payload.floor,
            capacity=payload.capacity,
            equipment=payload.equipment,
            is_active=payload.is_active,
        )
        return RoomRead.model_validate(room)

    @router.delete("/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def archive_room(
        room_id: uuid.UUID,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> Response:
        await service.archive_room(session, settings, room_id=room_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
