import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BookingCreate(BaseModel):
    room_id: uuid.UUID
    user_id: uuid.UUID
    discipline_id: uuid.UUID
    group_name: str = Field(min_length=2, max_length=80)
    teacher_name: str | None = Field(default=None, max_length=200)
    start_at: datetime
    end_at: datetime
    idempotency_key: str | None = Field(default=None, max_length=255)

    @field_validator("group_name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank")
        return stripped

    @field_validator("teacher_name")
    @classmethod
    def strip_teacher_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank")
        return stripped


class BookingUpdate(BaseModel):
    status: str | None = None
    cancel_reason: str | None = None


class BookingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    room_id: uuid.UUID
    user_id: uuid.UUID
    discipline_id: uuid.UUID
    group_name: str
    teacher_name: str | None
    start_at: datetime
    end_at: datetime
    status: str
    cancel_reason: str | None
    idempotency_key: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class BookingPage(BaseModel):
    items: list[BookingRead]
    total: int
    limit: int
    offset: int


class CancelBookingRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class RescheduleBookingRequest(BaseModel):
    new_start_at: datetime
    new_end_at: datetime

    @field_validator("new_start_at", "new_end_at")
    @classmethod
    def validate_interval(cls, value: datetime) -> datetime:
        # Timezone handling will be done in the service
        return value
