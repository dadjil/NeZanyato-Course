import asyncio
import uuid
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy import DateTime, Index, Integer, String, Text, Uuid, delete, func, select, text
from sqlalchemy.engine import CursorResult
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import Mapped, mapped_column

from nezanyato_common.db.base import Base, JSONType
from nezanyato_common.kafka.events import EventEnvelope
from nezanyato_common.kafka.producer import EventPublisher
from nezanyato_common.logging import get_logger

logger = get_logger(__name__)


class OutboxMessage(Base):
    __tablename__ = "outbox_messages"
    __table_args__ = (
        Index(
            "ix_outbox_messages_pending",
            "created_at",
            postgresql_where=text("published_at IS NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    topic: Mapped[str] = mapped_column(String(128), nullable=False)
    message_key: Mapped[str] = mapped_column(String(255), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    last_error: Mapped[str | None] = mapped_column(Text, default=None)


def enqueue_event(
    session: AsyncSession,
    *,
    topic: str,
    key: str,
    event: EventEnvelope,
) -> OutboxMessage:
    message = OutboxMessage(
        topic=topic,
        message_key=key,
        payload=event.model_dump(mode="json"),
    )
    session.add(message)
    return message


class OutboxDispatcher:
    def __init__(
        self,
        *,
        session_factory: async_sessionmaker[AsyncSession],
        publisher: EventPublisher,
        batch_size: int = 100,
        poll_interval: float = 1.0,
    ) -> None:
        self._session_factory = session_factory
        self._publisher = publisher
        self._batch_size = batch_size
        self._poll_interval = poll_interval

    async def dispatch_once(self) -> int:
        async with self._session_factory() as session:
            statement = (
                select(OutboxMessage)
                .where(OutboxMessage.published_at.is_(None))
                .order_by(OutboxMessage.created_at)
                .limit(self._batch_size)
                .with_for_update(skip_locked=True)
            )
            messages = list((await session.scalars(statement)).all())
            if not messages:
                return 0

            published = 0
            for message in messages:
                event = EventEnvelope.model_validate(message.payload)
                try:
                    await self._publisher.publish(message.topic, message.message_key, event)
                except Exception as exc:
                    message.attempts += 1
                    message.last_error = f"{type(exc).__name__}: {exc}"[:2000]
                    logger.warning(
                        "outbox_publish_failed",
                        message_id=str(message.id),
                        topic=message.topic,
                        attempts=message.attempts,
                        error=message.last_error,
                    )
                    break
                message.published_at = datetime.now(UTC)
                published += 1

            await session.commit()
            return published

    async def run(self, stop_event: asyncio.Event) -> None:
        while not stop_event.is_set():
            try:
                published = await self.dispatch_once()
            except Exception:
                logger.exception("outbox_dispatch_failed")
                published = 0
            if published == 0:
                try:
                    await asyncio.wait_for(stop_event.wait(), timeout=self._poll_interval)
                except TimeoutError:
                    continue


async def purge_published(session: AsyncSession, *, older_than: datetime) -> int:
    result = cast(
        CursorResult[Any],
        await session.execute(
            delete(OutboxMessage).where(
                OutboxMessage.published_at.is_not(None),
                OutboxMessage.published_at < older_than,
            )
        ),
    )
    return result.rowcount or 0
