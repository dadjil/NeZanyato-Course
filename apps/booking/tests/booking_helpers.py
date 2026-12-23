import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from httpx import AsyncClient
from nezanyato_common.kafka.events import EventEnvelope, EventType
from nezanyato_common.kafka.outbox import OutboxMessage
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

API_PREFIX = "/api/booking"


def booking_payload(
    *,
    room_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    discipline_id: uuid.UUID | None = None,
    group_name: str = "IU5-31B",
    teacher_name: str | None = "Smith",
    start_at: datetime | None = None,
    end_at: datetime | None = None,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    start = start_at or datetime.now(UTC).replace(microsecond=0) + timedelta(days=1)
    end = end_at or start + timedelta(hours=2)
    payload: dict[str, Any] = {
        "room_id": str(room_id or uuid.uuid4()),
        "user_id": str(user_id or uuid.uuid4()),
        "discipline_id": str(discipline_id or uuid.uuid4()),
        "group_name": group_name,
        "teacher_name": teacher_name,
        "start_at": start.isoformat(),
        "end_at": end.isoformat(),
    }
    if idempotency_key is not None:
        payload["idempotency_key"] = idempotency_key
    return payload


async def create_booking(client: AsyncClient, **kwargs: Any) -> dict[str, Any]:
    response = await client.post(f"{API_PREFIX}/bookings", json=booking_payload(**kwargs))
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
