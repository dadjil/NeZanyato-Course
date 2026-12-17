import asyncio
import uuid
from typing import Any

from aiokafka import AIOKafkaConsumer
from nezanyato_common.db import create_engine
from nezanyato_common.kafka.events import TOPIC_BOOKING_EVENTS, EventEnvelope, EventType
from nezanyato_common.logging import get_logger
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from notification_service.config import Settings
from notification_service.email import send_email
from notification_service.service import create_notification

logger = get_logger(__name__)


def booking_event_message(event_type: EventType, event_payload: dict[str, Any]) -> tuple[str, str]:
    if event_type is EventType.BOOKING_CREATED:
        group_name = str(event_payload.get("group_name", "Группа"))
        start_at = event_payload.get("start_at")
        end_at = event_payload.get("end_at")
        title = "Бронирование создано"
        body = f"Бронирование «{group_name}» создано."
        if start_at is not None and end_at is not None:
            body += f" Интервал: {start_at} по {end_at}."
    elif event_type is EventType.BOOKING_CANCELLED:
        title = "Бронирование отменено"
        body = "Бронирование отменено."
        reason = event_payload.get("cancel_reason")
        if reason is not None and str(reason).strip():
            body += f" Причина: {reason}."
    elif event_type is EventType.BOOKING_RESCHEDULED:
        title = "Бронирование изменено"
        new_start_at = event_payload.get("new_start_at")
        new_end_at = event_payload.get("new_end_at")
        body = "Бронирование изменено."
        if new_start_at is not None and new_end_at is not None:
            body += f" Новый интервал: {new_start_at} по {new_end_at}."
    else:
        raise ValueError(f"Unsupported booking event type: {event_type}")

    return title, body


async def _send_booking_email(
    settings: Settings,
    user_id: uuid.UUID,
    title: str,
    body: str,
) -> None:
    """Send an email to the user for a booking event.

    The recipient email is looked up from the auth database. If the auth
    database URL is not configured, email sending is skipped.
    """
    if settings.auth_database_url is None:
        return

    engine = create_engine(settings.auth_database_url)
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                text("SELECT email FROM users WHERE id = :user_id"),
                {"user_id": str(user_id)},
            )
            email = result.scalar()
        if email is None:
            logger.warning("booking_email_user_not_found", user_id=str(user_id))
            return
        subject = f"NeZanyato: {title}"
        await send_email(settings, to=email, subject=subject, text=body)
    finally:
        await engine.dispose()


async def consume_booking_events(
    session_factory: async_sessionmaker[AsyncSession],
    bootstrap_servers: str,
    stop_event: asyncio.Event,
    settings: Settings,
) -> None:
    consumer = AIOKafkaConsumer(
        TOPIC_BOOKING_EVENTS,
        bootstrap_servers=bootstrap_servers,
        group_id="notification-service",
        auto_offset_reset="earliest",
    )
    await consumer.start()
    try:
        async for message in consumer:
            if stop_event.is_set():
                break
            try:
                event = EventEnvelope.model_validate_json(message.value.decode("utf-8"))
            except Exception:
                logger.warning("booking_event_decode_failed", value=message.value[:200])
                continue

            if event.event_type not in {
                EventType.BOOKING_CREATED,
                EventType.BOOKING_CANCELLED,
                EventType.BOOKING_RESCHEDULED,
            }:
                continue

            try:
                user_id = uuid.UUID(str(event.payload["user_id"]))
                title, body = booking_event_message(event.event_type, event.payload)
                async with session_factory() as session:
                    await create_notification(
                        session,
                        user_id=user_id,
                        title=title,
                        body=body,
                        notification_type="booking",
                    )
                await consumer.commit()
                try:
                    await _send_booking_email(settings, user_id, title, body)
                except Exception:
                    booking_id = event.payload.get("booking_id")
                    logger.exception(
                        "booking_event_email_failed",
                        booking_id=booking_id,
                    )
            except Exception:
                booking_id = event.payload.get("booking_id")
                logger.exception(
                    "booking_event_notification_failed",
                    booking_id=booking_id,
                )
    finally:
        await consumer.stop()
