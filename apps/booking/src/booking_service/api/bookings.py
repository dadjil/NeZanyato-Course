import uuid
from typing import Any

from booking_service import service
from booking_service.api.deps import (
    CsrfDep,
    CurrentUserDep,
    SessionDep,
)
from booking_service.config import Settings as SettingsModel
from booking_service.models import Booking
from booking_service.schemas import (
    BookingCreate,
    BookingPage,
    BookingRead,
    CancelBookingRequest,
    RescheduleBookingRequest,
)
from fastapi import APIRouter, Query, status
from nezanyato_common.web.errors import NotFoundError
from sqlalchemy import func, select


def build_bookings_router() -> APIRouter:
    router = APIRouter(prefix="/bookings", tags=["bookings"])

    @router.get("", response_model=BookingPage)
    async def list_bookings(
        _user: CurrentUserDep,
        session: SessionDep,
        room_id: uuid.UUID | None = Query(default=None),
        status: str | None = Query(default=None),
        discipline_id: uuid.UUID | None = Query(default=None),
        limit: int = Query(default=20, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ) -> BookingPage:

        conditions: list[Any] = []
        if room_id is not None:
            conditions.append(Booking.room_id == room_id)
        if status is not None:
            conditions.append(Booking.status == status)
        if discipline_id is not None:
            conditions.append(Booking.discipline_id == discipline_id)

        total = await session.scalar(select(func.count()).select_from(Booking).where(*conditions))

        statement = (
            select(Booking)
            .where(*conditions)
            .order_by(Booking.start_at.desc(), Booking.id)
            .limit(limit)
            .offset(offset)
        )
        bookings = list((await session.scalars(statement)).all())
        return BookingPage(
            items=[BookingRead.model_validate(b) for b in bookings],
            total=total or 0,
            limit=limit,
            offset=offset,
        )

    @router.post(
        "",
        response_model=BookingRead,
        status_code=status.HTTP_201_CREATED,
    )
    async def create_booking(
        payload: BookingCreate,
        _user: CurrentUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsModel,
    ) -> BookingRead:
        # Delegate to service layer
        booking = await service.create_booking(
            session=session,
            settings=settings,
            room_id=payload.room_id,
            user_id=payload.user_id,
            discipline_id=payload.discipline_id,
            group_name=payload.group_name,
            teacher_name=payload.teacher_name,
            start_at=payload.start_at,
            end_at=payload.end_at,
            idempotency_key=payload.idempotency_key,
        )

        return BookingRead.model_validate(booking)

    @router.get("/{booking_id}", response_model=BookingRead)
    async def get_booking(
        booking_id: uuid.UUID,
        _user: CurrentUserDep,
        session: SessionDep,
    ) -> BookingRead:
        booking = await session.get(Booking, booking_id)
        if booking is None or not booking.is_active:
            raise NotFoundError("Booking not found", code="booking_not_found")
        return BookingRead.model_validate(booking)

    @router.patch("/{booking_id}/cancel", response_model=BookingRead)
    async def cancel_booking(
        booking_id: uuid.UUID,
        _user: CurrentUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsModel,
        payload: CancelBookingRequest,
    ) -> BookingRead:
        booking = await service.cancel_booking(
            session=session,
            settings=settings,
            booking_id=booking_id,
            reason=payload.reason,
        )
        return BookingRead.model_validate(booking)

    @router.patch("/{booking_id}/reschedule", response_model=BookingRead)
    async def reschedule_booking(
        booking_id: uuid.UUID,
        _user: CurrentUserDep,
        _csrf: CsrfDep,
        session: SessionDep,
        settings: SettingsModel,
        payload: RescheduleBookingRequest,
    ) -> BookingRead:
        booking = await service.reschedule_booking(
            session=session,
            settings=settings,
            booking_id=booking_id,
            new_start_at=payload.new_start_at,
            new_end_at=payload.new_end_at,
        )
        return BookingRead.model_validate(booking)

    return router
