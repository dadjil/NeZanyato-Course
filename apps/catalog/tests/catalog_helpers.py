import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from httpx import AsyncClient
from nezanyato_common.kafka.events import EventEnvelope, EventType, ScheduleChange
from nezanyato_common.kafka.outbox import OutboxMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

API_PREFIX = "/api/catalog"


async def create_room(
    client: AsyncClient,
    *,
    building: str = "Main building",
    name: str | None = None,
    capacity: int = 40,
    equipment: list[str] | None = None,
) -> dict[str, Any]:
    response = await client.post(
        f"{API_PREFIX}/rooms",
        json={
            "building": building,
            "name": name or f"Room {uuid.uuid4().hex[:8]}",
            "floor": 2,
            "capacity": capacity,
            "equipment": equipment or ["projector"],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_discipline(
    client: AsyncClient,
    *,
    code: str | None = None,
    title: str = "Software Engineering",
) -> dict[str, Any]:
    response = await client.post(
        f"{API_PREFIX}/disciplines",
        json={
            "code": code or f"D{uuid.uuid4().hex[:6].upper()}",
            "title": title,
            "description": "Local test discipline",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def create_entry(
    client: AsyncClient,
    *,
    room_id: str,
    discipline_id: str,
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    group_name: str = "IU5-31B",
) -> dict[str, Any]:
    start = start_at or datetime.now(UTC) + timedelta(days=1)
    end = end_at or start + timedelta(hours=2)
    response = await client.post(
        f"{API_PREFIX}/schedule",
        json={
            "room_id": room_id,
            "discipline_id": discipline_id,
            "group_name": group_name,
            "teacher_name": "Smith",
            "start_at": start.isoformat(),
            "end_at": end.isoformat(),
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def get_outbox_events(
    session_factory: async_sessionmaker[AsyncSession],
) -> list[tuple[str, str, EventEnvelope]]:
    async with session_factory() as session:
        messages = list(
            (
                await session.scalars(
                    select(OutboxMessage).order_by(OutboxMessage.created_at, OutboxMessage.id),
                )
            ).all()
        )
    return [
        (message.topic, message.message_key, EventEnvelope.model_validate(message.payload))
        for message in messages
    ]


def find_event(
    events: list[tuple[str, str, EventEnvelope]],
    event_type: EventType,
) -> tuple[str, str, EventEnvelope]:
    for record in events:
        if record[2].event_type == event_type:
            return record
    raise AssertionError(f"Event {event_type} was not published")


def find_schedule_event(
    events: list[tuple[str, str, EventEnvelope]],
    operation: ScheduleChange,
) -> tuple[str, str, EventEnvelope]:
    for record in events:
        event = record[2]
        if (
            event.event_type == EventType.SCHEDULE_PUBLISHED
            and event.payload.get("operation") == operation.value
        ):
            return record
    raise AssertionError(f"Schedule event {operation} was not published")
