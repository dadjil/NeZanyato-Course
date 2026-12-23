import uuid
from datetime import UTC, datetime
from typing import Any

from nezanyato_common.kafka.events import EventEnvelope, EventType
from nezanyato_common.kafka.outbox import enqueue_event
from nezanyato_common.logging import get_logger
from nezanyato_common.web.errors import BadRequestError, ConflictError, NotFoundError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from booking_service.config import Settings
from booking_service.models import Booking

logger = get_logger(__name__)


async def create_booking(
    session: AsyncSession,
    settings: Settings,
    *,
    room_id: uuid.UUID,
    user_id: uuid.UUID,
    discipline_id: uuid.UUID,
    group_name: str,
    teacher_name: str | None,
    start_at: datetime,
    end_at: datetime,
    idempotency_key: str | None = None,
) -> Booking:
    start = _as_utc(start_at)
    end = _as_utc(end_at)
    if start >= end:
        raise BadRequestError("start_at must be before end_at", code="invalid_interval")

    # Check for existing booking with same idempotency key before conflict detection
    if idempotency_key:
        existing = await session.scalar(
            select(Booking).where(
                Booking.idempotency_key == idempotency_key,
                Booking.is_active.is_(True),
            )
        )
        if existing:
            return existing  # Return existing booking for idempotent operation

    # Check for overlapping active bookings in the same room
    overlapping = (
        await session.scalars(
            select(Booking).where(
                Booking.room_id == room_id,
                Booking.is_active.is_(True),
                Booking.status == "confirmed",
                Booking.start_at < end,
                Booking.end_at > start,
            )
        )
    ).all()

    if overlapping:
        raise ConflictError(
            "Room is already booked for the requested time interval",
            code="booking_overlap",
        )

    booking = Booking(
        room_id=room_id,
        user_id=user_id,
        discipline_id=discipline_id,
        group_name=group_name,
        teacher_name=teacher_name,
        start_at=start,
        end_at=end,
        status="confirmed",
        idempotency_key=idempotency_key,
    )
    session.add(booking)
    await session.flush()
    await session.commit()
    await session.refresh(booking)

    # Enqueue booking created event
    _enqueue_booking_event(
        session,
        settings,
        EventType.BOOKING_CREATED,
        key=str(booking.id),
        payload={
            "booking_id": str(booking.id),
            "room_id": str(booking.room_id),
            "user_id": str(booking.user_id),
            "discipline_id": str(booking.discipline_id),
            "group_name": booking.group_name,
            "teacher_name": booking.teacher_name,
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
            "version": booking.version,
        },
    )
    await session.commit()

    logger.info(
        "booking_created",
        booking_id=str(booking.id),
        room_id=str(booking.room_id),
    )
    return booking


async def cancel_booking(
    session: AsyncSession,
    settings: Settings,
    *,
    booking_id: uuid.UUID,
    reason: str | None = None,
) -> Booking:
    booking = await session.get(Booking, booking_id)
    if booking is None or not booking.is_active:
        raise NotFoundError("Booking not found", code="booking_not_found")

    booking.cancel(reason=reason)
    await session.commit()
    await session.refresh(booking)

    # Enqueue booking cancelled event
    _enqueue_booking_event(
        session,
        settings,
        EventType.BOOKING_CANCELLED,
        key=str(booking.id),
        payload={
            "booking_id": str(booking.id),
            "room_id": str(booking.room_id),
            "user_id": str(booking.user_id),
            "discipline_id": str(booking.discipline_id),
            "cancel_reason": reason,
            "version": booking.version,
        },
    )
    await session.commit()

    logger.info(
        "booking_cancelled",
        booking_id=str(booking.id),
        reason=reason,
    )
    return booking


async def reschedule_booking(
    session: AsyncSession,
    settings: Settings,
    *,
    booking_id: uuid.UUID,
    new_start_at: datetime,
    new_end_at: datetime,
) -> Booking:
    booking = await session.get(Booking, booking_id)
    if booking is None or not booking.is_active:
        raise NotFoundError("Booking not found", code="booking_not_found")

    new_start = _as_utc(new_start_at)
    new_end = _as_utc(new_end_at)
    if new_start >= new_end:
        raise BadRequestError("new_start_at must be before new_end_at", code="invalid_interval")

    # Check for overlapping active bookings in the same room (excluding this booking)
    overlapping = (
        await session.scalars(
            select(Booking).where(
                Booking.room_id == booking.room_id,
                Booking.is_active.is_(True),
                Booking.status == "confirmed",
                Booking.id != booking.id,
                Booking.start_at < new_end,
                Booking.end_at > new_start,
            )
        )
    ).all()

    if overlapping:
        raise ConflictError(
            "Room is already booked for the requested time interval",
            code="booking_overlap",
        )

    booking.reschedule(new_start_at=new_start, new_end_at=new_end)
    await session.commit()
    await session.refresh(booking)

    # Enqueue booking rescheduled event
    _enqueue_booking_event(
        session,
        settings,
        EventType.BOOKING_RESCHEDULED,
        key=str(booking.id),
        payload={
            "booking_id": str(booking.id),
            "room_id": str(booking.room_id),
            "user_id": str(booking.user_id),
            "discipline_id": str(booking.discipline_id),
            "new_start_at": new_start.isoformat(),
            "new_end_at": new_end.isoformat(),
            "version": booking.version,
        },
    )
    await session.commit()

    logger.info(
        "booking_rescheduled",
        booking_id=str(booking.id),
        new_start_at=new_start.isoformat(),
    )
    return booking


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


def _enqueue_booking_event(
    session: AsyncSession,
    settings: Settings,
    event_type: EventType,
    *,
    key: str,
    payload: dict[str, Any],
) -> None:
    enqueue_event(
        session,
        topic="nezanyato.booking.events.v1",
        key=key,
        event=EventEnvelope(
            event_type=event_type,
            producer=settings.service_name,
            payload=payload,
        ),
    )
