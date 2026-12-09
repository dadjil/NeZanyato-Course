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
from catalog_service.schemas import (
    ScheduleEntryCreate,
    ScheduleEntryPage,
    ScheduleEntryRead,
    ScheduleEntryUpdate,
)


def build_schedule_router() -> APIRouter:
    router = APIRouter(prefix="/schedule", tags=["schedule"])

    @router.get("", response_model=ScheduleEntryPage)
    async def list_entries(
        _user: CurrentUserDep,
        session: SessionDep,
        room_id: uuid.UUID | None = None,
        discipline_id: uuid.UUID | None = None,
        from_at: datetime | None = None,
        to_at: datetime | None = None,
        include_inactive: bool = False,
        limit: int = Query(default=50, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> ScheduleEntryPage:
        entries, total = await service.list_schedule_entries(
            session,
            room_id=room_id,
            discipline_id=discipline_id,
            from_at=from_at,
            to_at=to_at,
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )
        return ScheduleEntryPage(
            items=[ScheduleEntryRead.model_validate(entry) for entry in entries],
            total=total,
            limit=limit,
            offset=offset,
        )

    @router.post("", response_model=ScheduleEntryRead, status_code=status.HTTP_201_CREATED)
    async def create_entry(
        payload: ScheduleEntryCreate,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> ScheduleEntryRead:
        entry = await service.create_schedule_entry(
            session,
            settings,
            room_id=payload.room_id,
            discipline_id=payload.discipline_id,
            group_name=payload.group_name,
            teacher_name=payload.teacher_name,
            start_at=payload.start_at,
            end_at=payload.end_at,
        )
        return ScheduleEntryRead.model_validate(entry)

    @router.patch("/{entry_id}", response_model=ScheduleEntryRead)
    async def update_entry(
        entry_id: uuid.UUID,
        payload: ScheduleEntryUpdate,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> ScheduleEntryRead:
        entry = await service.update_schedule_entry(
            session,
            settings,
            entry_id=entry_id,
            room_id=payload.room_id,
            discipline_id=payload.discipline_id,
            group_name=payload.group_name,
            teacher_name=payload.teacher_name,
            start_at=payload.start_at,
            end_at=payload.end_at,
        )
        return ScheduleEntryRead.model_validate(entry)

    @router.delete("/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def cancel_entry(
        entry_id: uuid.UUID,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> Response:
        await service.cancel_schedule_entry(session, settings, entry_id=entry_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
