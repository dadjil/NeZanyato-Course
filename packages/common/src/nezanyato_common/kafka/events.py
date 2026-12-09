import uuid
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

TOPIC_USER_EVENTS = "nezanyato.user.events.v1"
TOPIC_CATALOG_EVENTS = "nezanyato.catalog.events.v1"
TOPIC_BOOKING_EVENTS = "nezanyato.booking.events.v1"

ALL_TOPICS = (TOPIC_USER_EVENTS, TOPIC_CATALOG_EVENTS, TOPIC_BOOKING_EVENTS)


class ScheduleChange(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    CANCELLED = "cancelled"


class EventType(StrEnum):
    USER_REGISTERED = "user.registered"
    USER_ROLE_CHANGED = "user.role_changed"
    USER_ACTIVATED = "user.activated"
    USER_DEACTIVATED = "user.deactivated"

    ROOM_CREATED = "room.created"
    ROOM_UPDATED = "room.updated"
    ROOM_ARCHIVED = "room.archived"

    DISCIPLINE_CREATED = "discipline.created"
    DISCIPLINE_UPDATED = "discipline.updated"
    DISCIPLINE_ARCHIVED = "discipline.archived"

    SCHEDULE_PUBLISHED = "schedule.published"

    BOOKING_CREATED = "booking.created"
    BOOKING_CANCELLED = "booking.cancelled"
    BOOKING_RESCHEDULED = "booking.rescheduled"


class EventEnvelope(BaseModel):
    event_id: uuid.UUID = Field(default_factory=uuid.uuid4)
    event_type: EventType
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    producer: str
    version: int = 1
    correlation_id: str | None = None
    payload: dict[str, Any]

    def to_json(self) -> bytes:
        return self.model_dump_json().encode("utf-8")
