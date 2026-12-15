import uuid

from fastapi import APIRouter, Query, Response, status

from notification_service import service
from notification_service.api.deps import AdminUserDep, CsrfDep, CurrentUserDep, SessionDep
from notification_service.schemas import (
    ICalTokenRead,
    NotificationCreate,
    NotificationPage,
    NotificationRead,
)

router = APIRouter(tags=["notifications"])


@router.get("", response_model=NotificationPage)
async def list_notifications(
    current_user: CurrentUserDep,
    session: SessionDep,
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> NotificationPage:
    items, total = await service.list_notifications(
        session,
        user_id=current_user.id,
        limit=limit,
        offset=offset,
    )
    return NotificationPage(
        items=[NotificationRead.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=NotificationRead, status_code=status.HTTP_201_CREATED)
async def create_notification(
    payload: NotificationCreate,
    _admin: AdminUserDep,
    _csrf: CsrfDep,
    session: SessionDep,
) -> NotificationRead:
    notification = await service.create_notification(
        session,
        user_id=payload.user_id,
        title=payload.title,
        body=payload.body,
        notification_type=payload.type,
    )
    return NotificationRead.model_validate(notification)


@router.patch("/{notification_id}/read", response_model=NotificationRead)
async def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: CurrentUserDep,
    _csrf: CsrfDep,
    session: SessionDep,
) -> NotificationRead:
    notification = await service.mark_notification_read(
        session,
        notification_id=notification_id,
        user_id=current_user.id,
    )
    return NotificationRead.model_validate(notification)


@router.get("/ical-token", response_model=ICalTokenRead)
async def get_ical_token(
    current_user: CurrentUserDep,
    session: SessionDep,
) -> ICalTokenRead:
    token = await service.get_ical_token(session, user_id=current_user.id)
    return ICalTokenRead.model_validate(token)


@router.post("/ical-token", response_model=ICalTokenRead, status_code=status.HTTP_201_CREATED)
async def create_ical_token(
    current_user: CurrentUserDep,
    _csrf: CsrfDep,
    session: SessionDep,
) -> ICalTokenRead:
    token = await service.get_or_create_ical_token(session, user_id=current_user.id)
    return ICalTokenRead.model_validate(token)


@router.get("/ical/{token}", response_class=Response)
async def get_ical_feed(token: str, session: SessionDep) -> Response:
    feed = await service.get_ical_feed(session, token_value=token)
    return Response(content=feed, media_type="text/calendar; charset=utf-8")
