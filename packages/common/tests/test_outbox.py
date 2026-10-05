from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from nezanyato_common.db.base import Base
from nezanyato_common.kafka.events import EventEnvelope, EventType
from nezanyato_common.kafka.outbox import (
    OutboxDispatcher,
    OutboxMessage,
    enqueue_event,
    purge_published,
)
from nezanyato_common.kafka.producer import EventPublisher
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine


class RecordingPublisher:
    def __init__(self, error: Exception | None = None) -> None:
        self.published: list[tuple[str, str, EventEnvelope]] = []
        self.started = False
        self._error = error

    async def start(self) -> None:
        self.started = True

    async def publish(self, topic: str, key: str, event: EventEnvelope) -> None:
        if self._error is not None:
            raise self._error
        self.published.append((topic, key, event))

    async def stop(self) -> None:
        self.started = False


def assert_is_publisher(publisher: EventPublisher) -> None:
    assert publisher is not None


@pytest.fixture
async def session_factory() -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_async_engine("sqlite+aiosqlite://")
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


def build_event() -> EventEnvelope:
    return EventEnvelope(
        event_type=EventType.BOOKING_CREATED,
        producer="booking",
        payload={"booking_id": "6f1c1f1e-6a4d-4f2c-9f4c-1a2b3c4d5e6f"},
    )


async def test_outbox_message_is_published_and_marked(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    publisher = RecordingPublisher()
    assert_is_publisher(publisher)
    event = build_event()

    async with session_factory() as session:
        enqueue_event(session, topic="nezanyato.booking.events.v1", key="room-1", event=event)
        await session.commit()

    dispatcher = OutboxDispatcher(session_factory=session_factory, publisher=publisher)
    published = await dispatcher.dispatch_once()

    assert published == 1
    assert publisher.published[0][0] == "nezanyato.booking.events.v1"
    assert publisher.published[0][1] == "room-1"
    assert publisher.published[0][2].event_id == event.event_id

    async with session_factory() as session:
        message = (await session.scalars(select(OutboxMessage))).one()
        assert message.published_at is not None
        assert message.attempts == 0

    assert await dispatcher.dispatch_once() == 0


async def test_publish_failure_increments_attempts(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    publisher = RecordingPublisher(error=RuntimeError("broker is down"))

    async with session_factory() as session:
        enqueue_event(
            session,
            topic="nezanyato.booking.events.v1",
            key="room-1",
            event=build_event(),
        )
        await session.commit()

    dispatcher = OutboxDispatcher(session_factory=session_factory, publisher=publisher)
    published = await dispatcher.dispatch_once()

    assert published == 0
    async with session_factory() as session:
        message = (await session.scalars(select(OutboxMessage))).one()
        assert message.published_at is None
        assert message.attempts == 1
        assert "broker is down" in (message.last_error or "")


async def test_purge_removes_only_old_published_messages(
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    async with session_factory() as session:
        published_message = OutboxMessage(
            topic="nezanyato.booking.events.v1",
            message_key="old",
            payload=build_event().model_dump(mode="json"),
            published_at=datetime.now(UTC) - timedelta(days=30),
        )
        pending_message = OutboxMessage(
            topic="nezanyato.booking.events.v1",
            message_key="pending",
            payload=build_event().model_dump(mode="json"),
        )
        session.add_all([published_message, pending_message])
        await session.commit()

        removed = await purge_published(
            session,
            older_than=datetime.now(UTC) - timedelta(days=7),
        )
        await session.commit()

    assert removed == 1
    async with session_factory() as session:
        remaining = list((await session.scalars(select(OutboxMessage))).all())
        assert len(remaining) == 1
        assert remaining[0].message_key == "pending"
