import uuid

from fastapi import APIRouter, Query, Response, status

from catalog_service import service
from catalog_service.api.deps import (
    AdminUserDep,
    CurrentUserDep,
    CsrfDep,
    SessionDep,
    SettingsDep,
)
from catalog_service.schemas import (
    DisciplineCreate,
    DisciplinePage,
    DisciplineRead,
    DisciplineUpdate,
)


def build_disciplines_router() -> APIRouter:
    router = APIRouter(prefix="/disciplines", tags=["disciplines"])

    @router.get("", response_model=DisciplinePage)
    async def list_disciplines(
        _user: CurrentUserDep,
        session: SessionDep,
        query: str | None = None,
        include_inactive: bool = False,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
    ) -> DisciplinePage:
        disciplines, total = await service.list_disciplines(
            session,
            query=query,
            include_inactive=include_inactive,
            limit=limit,
            offset=offset,
        )
        return DisciplinePage(
            items=[DisciplineRead.model_validate(item) for item in disciplines],
            total=total,
            limit=limit,
            offset=offset,
        )

    @router.post("", response_model=DisciplineRead, status_code=status.HTTP_201_CREATED)
    async def create_discipline(
        payload: DisciplineCreate,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> DisciplineRead:
        discipline = await service.create_discipline(
            session,
            settings,
            code=payload.code,
            title=payload.title,
            description=payload.description,
        )
        return DisciplineRead.model_validate(discipline)

    @router.get("/{discipline_id}", response_model=DisciplineRead)
    async def get_discipline(
        discipline_id: uuid.UUID,
        _user: CurrentUserDep,
        session: SessionDep,
    ) -> DisciplineRead:
        discipline = await service.get_discipline(session, discipline_id)
        return DisciplineRead.model_validate(discipline)

    @router.patch("/{discipline_id}", response_model=DisciplineRead)
    async def update_discipline(
        discipline_id: uuid.UUID,
        payload: DisciplineUpdate,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> DisciplineRead:
        discipline = await service.update_discipline(
            session,
            settings,
            discipline_id=discipline_id,
            title=payload.title,
            description=payload.description,
            is_active=payload.is_active,
        )
        return DisciplineRead.model_validate(discipline)

    @router.delete("/{discipline_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def archive_discipline(
        discipline_id: uuid.UUID,
        _admin: AdminUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsDep,
    ) -> Response:
        await service.archive_discipline(session, settings, discipline_id=discipline_id)
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    return router
