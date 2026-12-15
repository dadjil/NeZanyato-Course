import secrets
import uuid
from datetime import UTC, datetime

from nezanyato_common.web.errors import NotFoundError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from notification_service.models import ICalToken, Notification


def _utc_now() -> datetime:
    return datetime.now(UTC)


async def list_notifications(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    limit: int,
    offset: int,
) -> tuple[list[Notification], int]:
    total = await session.scalar(
        select(func.count()).select_from(Notification).where(Notification.user_id == user_id)
    )
    statement = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc(), Notification.id)
        .limit(limit)
        .offset(offset)
    )
    items = list((await session.scalars(statement)).all())
    return items, total or 0


async def create_notification(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
    title: str,
    body: str,
    notification_type: str,
) -> Notification:
    notification = Notification(
        user_id=user_id,
        title=title,
        body=body,
        type=notification_type,
    )
    session.add(notification)
    await session.commit()
    await session.refresh(notification)
    return notification


async def mark_notification_read(
    session: AsyncSession,
    *,
    notification_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Notification:
    notification = await session.get(Notification, notification_id)
    if notification is None or notification.user_id != user_id:
        raise NotFoundError("Notification not found", code="notification_not_found")
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = _utc_now()
        await session.commit()
        await session.refresh(notification)
    return notification


async def get_or_create_ical_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> ICalToken:
    existing = await session.scalar(select(ICalToken).where(ICalToken.user_id == user_id))
    if existing is not None:
        if not existing.is_active:
            existing.is_active = True
            existing.token = secrets.token_urlsafe(48)
            await session.commit()
            await session.refresh(existing)
        return existing

    token = ICalToken(user_id=user_id, token=secrets.token_urlsafe(48), is_active=True)
    session.add(token)
    await session.commit()
    await session.refresh(token)
    return token


async def get_ical_token(
    session: AsyncSession,
    *,
    user_id: uuid.UUID,
) -> ICalToken:
    token = await session.scalar(select(ICalToken).where(ICalToken.user_id == user_id))
    if token is None or not token.is_active:
        raise NotFoundError("iCal token not found", code="ical_token_not_found")
    return token


async def get_ical_feed(
    session: AsyncSession,
    *,
    token_value: str,
) -> str:
    token = await session.scalar(
        select(ICalToken).where(
            ICalToken.token == token_value,
            ICalToken.is_active.is_(True),
        )
    )
    if token is None:
        raise NotFoundError("iCal token not found", code="ical_token_not_found")

    token.last_used_at = _utc_now()
    notifications = list(
        (
            await session.scalars(
                select(Notification)
                .where(Notification.user_id == token.user_id)
                .order_by(Notification.created_at.desc())
                .limit(100)
            )
        ).all()
    )
    await session.commit()

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//NeZanyato//Notifications//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:NeZanyato Notifications",
    ]
    for item in notifications:
        stamp = item.created_at.strftime("%Y%m%dT%H%M%SZ")
        uid = f"{item.id}@nezanyato.local"
        summary = _ical_escape(item.title)
        description = _ical_escape(item.body)
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{uid}",
                f"DTSTAMP:{stamp}",
                f"DTSTART:{stamp}",
                f"SUMMARY:{summary}",
                f"DESCRIPTION:{description}",
                f"CATEGORIES:{_ical_escape(item.type)}",
                "END:VEVENT",
            ]
        )
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def _ical_escape(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
        .replace("\r", "\\n")
    )
