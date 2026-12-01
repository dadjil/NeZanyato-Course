import uuid
from datetime import UTC, datetime
from typing import Any

from nezanyato_common.kafka.events import (
    TOPIC_CATALOG_EVENTS,
    EventEnvelope,
    EventType,
    ScheduleChange,
)
from nezanyato_common.kafka.outbox import enqueue_event
from nezanyato_common.logging import get_logger
from nezanyato_common.web.errors import BadRequestError, ConflictError, NotFoundError
from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from catalog_service.config import Settings
from catalog_service.models import Discipline, Room, ScheduleEntry

logger = get_logger(__name__)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


async def _commit_or_conflict(
    session: AsyncSession,
    *,
    code: str,
    detail: str,
) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError(detail, code=code) from exc


async def _flush_or_conflict(
    session: AsyncSession,
    *,
    code: str,
    detail: str,
) -> None:
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError(detail, code=code) from exc


def _enqueue_event(
    session: AsyncSession,
    settings: Settings,
    event_type: EventType,
    *,
    key: str,
    payload: dict[str, Any],
) -> None:
    enqueue_event(
        session,
        topic=TOPIC_CATALOG_EVENTS,
        key=key,
        event=EventEnvelope(
            event_type=event_type,
            producer=settings.service_name,
            payload=payload,
        ),
    )


def _room_payload(room: Room) -> dict[str, Any]:
    return {
        "room_id": str(room.id),
        "building": room.building,
        "name": room.name,
        "floor": room.floor,
        "capacity": room.capacity,
        "equipment": list(room.equipment),
        "is_active": room.is_active,
    }


def _discipline_payload(discipline: Discipline) -> dict[str, Any]:
    return {
        "discipline_id": str(discipline.id),
        "code": discipline.code,
        "title": discipline.title,
        "description": discipline.description,
        "is_active": discipline.is_active,
    }


def _schedule_payload(entry: ScheduleEntry, operation: ScheduleChange) -> dict[str, Any]:
    return {
        "entry_id": str(entry.id),
        "room_id": str(entry.room_id),
        "discipline_id": str(entry.discipline_id),
        "group_name": entry.group_name,
        "teacher_name": entry.teacher_name,
        "start_at": _as_utc(entry.start_at).isoformat(),
        "end_at": _as_utc(entry.end_at).isoformat(),
        "version": entry.version,
        "is_active": entry.is_active,
        "operation": operation.value,
    }


async def get_room(
    session: AsyncSession,
    room_id: uuid.UUID,
    *,
    include_inactive: bool = False,
) -> Room:
    room = await session.get(Room, room_id)
    if room is None or (not include_inactive and not room.is_active):
        raise NotFoundError("Room not found", code="room_not_found")
    return room


async def get_discipline(
    session: AsyncSession,
    discipline_id: uuid.UUID,
    *,
    include_inactive: bool = False,
) -> Discipline:
    discipline = await session.get(Discipline, discipline_id)
    if discipline is None or (not include_inactive and not discipline.is_active):
        raise NotFoundError("Discipline not found", code="discipline_not_found")
    return discipline


async def list_rooms(
    session: AsyncSession,
    *,
    building: str | None,
    min_capacity: int | None,
    include_inactive: bool,
    limit: int,
    offset: int,
) -> tuple[list[Room], int]:
    conditions: list[ColumnElement[bool]] = []
    if building:
        conditions.append(Room.building.ilike(f"%{building.strip()}%"))
    if min_capacity is not None:
        conditions.append(Room.capacity >= min_capacity)
    if not include_inactive:
        conditions.append(Room.is_active.is_(True))

    total = await session.scalar(select(func.count()).select_from(Room).where(*conditions))
    statement = (
        select(Room)
        .where(*conditions)
        .order_by(Room.building, Room.name, Room.id)
        .limit(limit)
        .offset(offset)
    )
    rooms = list((await session.scalars(statement)).all())
    return rooms, int(total or 0)


async def create_room(
    session: AsyncSession,
    settings: Settings,
    *,
    building: str,
    name: str,
    floor: int | None,
    capacity: int,
    equipment: list[str],
) -> Room:
    room = Room(
        building=building,
        name=name,
        floor=floor,
        capacity=capacity,
        equipment=sorted({item.strip() for item in equipment if item.strip()}),
        is_active=True,
    )
    session.add(room)
    await _flush_or_conflict(
        session,
        code="room_conflict",
        detail="A room with this name already exists in the building",
    )
    _enqueue_event(
        session,
        settings,
        EventType.ROOM_CREATED,
        key=str(room.id),
        payload=_room_payload(room),
    )
    await _commit_or_conflict(
        session,
        code="room_conflict",
        detail="A room with this name already exists in the building",
    )
    await session.refresh(room)
    logger.info("room_created", room_id=str(room.id), building=room.building)
    return room


async def _cancel_future_schedule_entries(
    session: AsyncSession,
    settings: Settings,
    *,
    room_id: uuid.UUID,
    now: datetime,
) -> None:
    statement = select(ScheduleEntry).where(
        ScheduleEntry.room_id == room_id,
        ScheduleEntry.is_active.is_(True),
        ScheduleEntry.end_at > now,
    )
    entries = list((await session.scalars(statement)).all())
    for entry in entries:
        entry.is_active = False
        entry.version += 1
        _enqueue_event(
            session,
            settings,
            EventType.SCHEDULE_PUBLISHED,
            key=str(entry.room_id),
            payload=_schedule_payload(entry, ScheduleChange.CANCELLED),
        )


async def update_room(
    session: AsyncSession,
    settings: Settings,
    *,
    room_id: uuid.UUID,
    building: str | None,
    name: str | None,
    floor: int | None,
    capacity: int | None,
    equipment: list[str] | None,
    is_active: bool | None,
) -> Room:
    room = await get_room(session, room_id, include_inactive=True)
    archive_requested = is_active is False and room.is_active
    changed = False

    if building is not None and building != room.building:
        room.building = building
        changed = True
    if name is not None and name != room.name:
        room.name = name
        changed = True
    if floor is not None and floor != room.floor:
        room.floor = floor
        changed = True
    if capacity is not None and capacity != room.capacity:
        room.capacity = capacity
        changed = True
    if equipment is not None:
        normalized = sorted({item.strip() for item in equipment if item.strip()})
        if normalized != list(room.equipment):
            room.equipment = normalized
            changed = True
    if is_active is not None and is_active != room.is_active:
        room.is_active = is_active
        changed = True

    if not changed:
        return room

    if archive_requested:
        await _cancel_future_schedule_entries(
            session,
            settings,
            room_id=room.id,
            now=datetime.now(UTC),
        )
        _enqueue_event(
            session,
            settings,
            EventType.ROOM_ARCHIVED,
            key=str(room.id),
            payload=_room_payload(room),
        )
    else:
        _enqueue_event(
            session,
            settings,
            EventType.ROOM_UPDATED,
            key=str(room.id),
            payload=_room_payload(room),
        )

    await _commit_or_conflict(
        session,
        code="room_conflict",
        detail="A room with this name already exists in the building",
    )
    await session.refresh(room)
    logger.info("room_updated", room_id=str(room.id), is_active=room.is_active)
    return room


async def archive_room(
    session: AsyncSession,
    settings: Settings,
    *,
    room_id: uuid.UUID,
) -> Room:
    room = await get_room(session, room_id, include_inactive=True)
    if not room.is_active:
        return room

    room.is_active = False
    await _cancel_future_schedule_entries(
        session,
        settings,
        room_id=room.id,
        now=datetime.now(UTC),
    )
    _enqueue_event(
        session,
        settings,
        EventType.ROOM_ARCHIVED,
        key=str(room.id),
        payload=_room_payload(room),
    )
    await session.commit()
    await session.refresh(room)
    logger.info("room_archived", room_id=str(room.id))
    return room


async def list_disciplines(
    session: AsyncSession,
    *,
    query: str | None,
    include_inactive: bool,
    limit: int,
    offset: int,
) -> tuple[list[Discipline], int]:
    conditions = []
    if query:
        pattern = f"%{query.strip()}%"
        conditions.append(
            or_(Discipline.code.ilike(pattern), Discipline.title.ilike(pattern)),
        )
    if not include_inactive:
        conditions.append(Discipline.is_active.is_(True))

    total = await session.scalar(
        select(func.count()).select_from(Discipline).where(*conditions),
    )
    statement = (
        select(Discipline)
        .where(*conditions)
        .order_by(Discipline.code, Discipline.id)
        .limit(limit)
        .offset(offset)
    )
    disciplines = list((await session.scalars(statement)).all())
    return disciplines, int(total or 0)


async def create_discipline(
    session: AsyncSession,
    settings: Settings,
    *,
    code: str,
    title: str,
    description: str | None,
) -> Discipline:
    discipline = Discipline(code=code, title=title, description=description, is_active=True)
    session.add(discipline)
    await _flush_or_conflict(
        session,
        code="discipline_conflict",
        detail="A discipline with this code already exists",
    )
    _enqueue_event(
        session,
        settings,
        EventType.DISCIPLINE_CREATED,
        key=str(discipline.id),
        payload=_discipline_payload(discipline),
    )
    await _commit_or_conflict(
        session,
        code="discipline_conflict",
        detail="A discipline with this code already exists",
    )
    await session.refresh(discipline)
    logger.info("discipline_created", discipline_id=str(discipline.id), code=discipline.code)
    return discipline


async def archive_discipline(
    session: AsyncSession,
    settings: Settings,
    *,
    discipline_id: uuid.UUID,
) -> Discipline:
    discipline = await get_discipline(session, discipline_id, include_inactive=True)
    if not discipline.is_active:
        return discipline

    future_entry = await session.scalar(
        select(ScheduleEntry.id)
        .where(
            ScheduleEntry.discipline_id == discipline_id,
            ScheduleEntry.is_active.is_(True),
            ScheduleEntry.end_at > datetime.now(UTC),
        )
        .limit(1),
    )
    if future_entry is not None:
        raise ConflictError(
            "Discipline has active future schedule entries",
            code="discipline_in_use",
        )

    discipline.is_active = False
    _enqueue_event(
        session,
        settings,
        EventType.DISCIPLINE_ARCHIVED,
        key=str(discipline.id),
        payload=_discipline_payload(discipline),
    )
    await session.commit()
    await session.refresh(discipline)
    logger.info("discipline_archived", discipline_id=str(discipline.id))
    return discipline


async def update_discipline(
    session: AsyncSession,
    settings: Settings,
    *,
    discipline_id: uuid.UUID,
    title: str | None,
    description: str | None,
    is_active: bool | None,
) -> Discipline:
    discipline = await get_discipline(session, discipline_id, include_inactive=True)
    if is_active is False and discipline.is_active:
        return await archive_discipline(session, settings, discipline_id=discipline_id)

    changed = False
    if title is not None and title != discipline.title:
        discipline.title = title
        changed = True
    if description is not None and description != discipline.description:
        discipline.description = description
        changed = True
    if is_active is True and not discipline.is_active:
        discipline.is_active = True
        changed = True

    if changed:
        _enqueue_event(
            session,
            settings,
            EventType.DISCIPLINE_UPDATED,
            key=str(discipline.id),
            payload=_discipline_payload(discipline),
        )
        await session.commit()
        await session.refresh(discipline)
        logger.info("discipline_updated", discipline_id=str(discipline.id))
    return discipline


async def _ensure_no_overlap(
    session: AsyncSession,
    *,
    room_id: uuid.UUID,
    start_at: datetime,
    end_at: datetime,
    exclude_entry_id: uuid.UUID | None = None,
) -> None:
    statement = select(ScheduleEntry.id).where(
        ScheduleEntry.room_id == room_id,
        ScheduleEntry.is_active.is_(True),
        ScheduleEntry.start_at < end_at,
        ScheduleEntry.end_at > start_at,
    )
    if exclude_entry_id is not None:
        statement = statement.where(ScheduleEntry.id != exclude_entry_id)
    conflicting_id = await session.scalar(statement.limit(1))
    if conflicting_id is not None:
        raise ConflictError(
            "Schedule entry overlaps an active entry in this room",
            code="schedule_overlap",
        )


async def get_schedule_entry(
    session: AsyncSession,
    entry_id: uuid.UUID,
    *,
    include_inactive: bool = False,
) -> ScheduleEntry:
    entry = await session.get(ScheduleEntry, entry_id)
    if entry is None or (not include_inactive and not entry.is_active):
        raise NotFoundError("Schedule entry not found", code="schedule_entry_not_found")
    return entry


async def list_schedule_entries(
    session: AsyncSession,
    *,
    room_id: uuid.UUID | None,
    discipline_id: uuid.UUID | None,
    from_at: datetime | None,
    to_at: datetime | None,
    include_inactive: bool,
    limit: int,
    offset: int,
) -> tuple[list[ScheduleEntry], int]:
    start_boundary = _as_utc(from_at) if from_at is not None else None
    end_boundary = _as_utc(to_at) if to_at is not None else None
    if start_boundary is not None and end_boundary is not None and start_boundary >= end_boundary:
        raise BadRequestError("from_at must be before to_at", code="invalid_interval")

    conditions = []
    if room_id is not None:
        conditions.append(ScheduleEntry.room_id == room_id)
    if discipline_id is not None:
        conditions.append(ScheduleEntry.discipline_id == discipline_id)
    if start_boundary is not None:
        conditions.append(ScheduleEntry.end_at > start_boundary)
    if end_boundary is not None:
        conditions.append(ScheduleEntry.start_at < end_boundary)
    if not include_inactive:
        conditions.append(ScheduleEntry.is_active.is_(True))

    total = await session.scalar(
        select(func.count()).select_from(ScheduleEntry).where(*conditions),
    )
    statement = (
        select(ScheduleEntry)
        .where(*conditions)
        .order_by(ScheduleEntry.start_at, ScheduleEntry.id)
        .limit(limit)
        .offset(offset)
    )
    entries = list((await session.scalars(statement)).all())
    return entries, int(total or 0)


async def create_schedule_entry(
    session: AsyncSession,
    settings: Settings,
    *,
    room_id: uuid.UUID,
    discipline_id: uuid.UUID,
    group_name: str,
    teacher_name: str | None,
    start_at: datetime,
    end_at: datetime,
) -> ScheduleEntry:
    start = _as_utc(start_at)
    end = _as_utc(end_at)
    if start >= end:
        raise BadRequestError("start_at must be before end_at", code="invalid_interval")

    await get_room(session, room_id)
    await get_discipline(session, discipline_id)
    await _ensure_no_overlap(
        session,
        room_id=room_id,
        start_at=start,
        end_at=end,
    )

    entry = ScheduleEntry(
        room_id=room_id,
        discipline_id=discipline_id,
        group_name=group_name,
        teacher_name=teacher_name,
        start_at=start,
        end_at=end,
        version=1,
        is_active=True,
    )
    session.add(entry)
    await session.flush()
    _enqueue_event(
        session,
        settings,
        EventType.SCHEDULE_PUBLISHED,
        key=str(entry.room_id),
        payload=_schedule_payload(entry, ScheduleChange.CREATED),
    )
    await session.commit()
    await session.refresh(entry)
    logger.info("schedule_entry_created", entry_id=str(entry.id), room_id=str(entry.room_id))
    return entry


async def update_schedule_entry(
    session: AsyncSession,
    settings: Settings,
    *,
    entry_id: uuid.UUID,
    room_id: uuid.UUID | None,
    discipline_id: uuid.UUID | None,
    group_name: str | None,
    teacher_name: str | None,
    start_at: datetime | None,
    end_at: datetime | None,
) -> ScheduleEntry:
    entry = await get_schedule_entry(session, entry_id)
    target_room_id = room_id if room_id is not None else entry.room_id
    target_discipline_id = discipline_id if discipline_id is not None else entry.discipline_id
    target_start = _as_utc(start_at) if start_at is not None else _as_utc(entry.start_at)
    target_end = _as_utc(end_at) if end_at is not None else _as_utc(entry.end_at)
    if target_start >= target_end:
        raise BadRequestError("start_at must be before end_at", code="invalid_interval")

    await get_room(session, target_room_id)
    await get_discipline(session, target_discipline_id)
    await _ensure_no_overlap(
        session,
        room_id=target_room_id,
        start_at=target_start,
        end_at=target_end,
        exclude_entry_id=entry.id,
    )

    if room_id is not None:
        entry.room_id = target_room_id
    if discipline_id is not None:
        entry.discipline_id = target_discipline_id
    if group_name is not None:
        entry.group_name = group_name
    if teacher_name is not None:
        entry.teacher_name = teacher_name
    entry.start_at = target_start
    entry.end_at = target_end
    entry.version += 1

    _enqueue_event(
        session,
        settings,
        EventType.SCHEDULE_PUBLISHED,
        key=str(entry.room_id),
        payload=_schedule_payload(entry, ScheduleChange.UPDATED),
    )
    await session.commit()
    await session.refresh(entry)
    logger.info(
        "schedule_entry_updated",
        entry_id=str(entry.id),
        version=entry.version,
    )
    return entry


async def cancel_schedule_entry(
    session: AsyncSession,
    settings: Settings,
    *,
    entry_id: uuid.UUID,
) -> ScheduleEntry:
    entry = await get_schedule_entry(session, entry_id)
    entry.is_active = False
    entry.version += 1
    _enqueue_event(
        session,
        settings,
        EventType.SCHEDULE_PUBLISHED,
        key=str(entry.room_id),
        payload=_schedule_payload(entry, ScheduleChange.CANCELLED),
    )
    await session.commit()
    await session.refresh(entry)
    logger.info("schedule_entry_cancelled", entry_id=str(entry.id), version=entry.version)
    return entry


async def list_available_rooms(
    session: AsyncSession,
    *,
    start_at: datetime,
    end_at: datetime,
    building: str | None,
    min_capacity: int | None,
    limit: int,
    offset: int,
) -> tuple[list[Room], int]:
    start = _as_utc(start_at)
    end = _as_utc(end_at)
    if start >= end:
        raise BadRequestError("start_at must be before end_at", code="invalid_interval")

    busy_room_ids = select(ScheduleEntry.room_id).where(
        ScheduleEntry.is_active.is_(True),
        ScheduleEntry.start_at < end,
        ScheduleEntry.end_at > start,
    )
    conditions: list[ColumnElement[bool]] = [
        Room.is_active.is_(True),
        Room.id.not_in(busy_room_ids),
    ]
    if building:
        conditions.append(Room.building.ilike(f"%{building.strip()}%"))
    if min_capacity is not None:
        conditions.append(Room.capacity >= min_capacity)

    total = await session.scalar(select(func.count()).select_from(Room).where(*conditions))
    statement = (
        select(Room)
        .where(*conditions)
        .order_by(Room.building, Room.name, Room.id)
        .limit(limit)
        .offset(offset)
    )
    rooms = list((await session.scalars(statement)).all())
    return rooms, int(total or 0)
