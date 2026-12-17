import uuid
from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

EQUIPMENT_MAX_ITEMS = 30
EQUIPMENT_MAX_LENGTH = 60


class RoomCreate(BaseModel):
    building: str = Field(min_length=1, max_length=120)
    name: str = Field(min_length=1, max_length=80)
    floor: int | None = Field(default=None, ge=-20, le=100)
    capacity: int = Field(ge=1, le=1000)
    equipment: list[str] = Field(default_factory=list, max_length=EQUIPMENT_MAX_ITEMS)

    @field_validator("building", "name")
    @classmethod
    def strip_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank")
        return stripped

    @field_validator("equipment")
    @classmethod
    def normalize_equipment(cls, values: list[str]) -> list[str]:
        normalized = sorted({item.strip() for item in values if item.strip()})
        if len(normalized) > EQUIPMENT_MAX_ITEMS:
            raise ValueError(f"At most {EQUIPMENT_MAX_ITEMS} equipment items are allowed")
        if any(len(item) > EQUIPMENT_MAX_LENGTH for item in normalized):
            raise ValueError(f"Equipment item must be at most {EQUIPMENT_MAX_LENGTH} characters")
        return normalized


class RoomUpdate(BaseModel):
    building: str | None = Field(default=None, min_length=1, max_length=120)
    name: str | None = Field(default=None, min_length=1, max_length=80)
    floor: int | None = Field(default=None, ge=-20, le=100)
    capacity: int | None = Field(default=None, ge=1, le=1000)
    equipment: list[str] | None = Field(default=None, max_length=EQUIPMENT_MAX_ITEMS)
    is_active: bool | None = None

    @field_validator("building", "name")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank")
        return stripped

    @field_validator("equipment")
    @classmethod
    def normalize_equipment(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        normalized = sorted({item.strip() for item in values if item.strip()})
        if len(normalized) > EQUIPMENT_MAX_ITEMS:
            raise ValueError(f"At most {EQUIPMENT_MAX_ITEMS} equipment items are allowed")
        if any(len(item) > EQUIPMENT_MAX_LENGTH for item in normalized):
            raise ValueError(f"Equipment item must be at most {EQUIPMENT_MAX_LENGTH} characters")
        return normalized

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> Self:
        if all(value is None for value in self.model_dump().values()):
            raise ValueError("At least one field must be provided")
        return self


class RoomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    building: str
    name: str
    floor: int | None
    capacity: int
    equipment: list[str]
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RoomPage(BaseModel):
    items: list[RoomRead]
    total: int
    limit: int
    offset: int


class DisciplineCreate(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("code")
    @classmethod
    def normalize_code(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not all(character.isalnum() or character in "._-" for character in normalized):
            raise ValueError("Code may contain letters, digits, dot, dash and underscore")
        if any(character.isalpha() and not character.isupper() for character in normalized):
            raise ValueError("Code must use uppercase letters")
        return normalized

    @field_validator("title", "description")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank")
        return stripped


class DisciplineUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    is_active: bool | None = None

    @field_validator("title", "description")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank")
        return stripped

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> Self:
        if self.title is None and self.description is None and self.is_active is None:
            raise ValueError("At least one field must be provided")
        return self


class DisciplineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    title: str
    description: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class DisciplinePage(BaseModel):
    items: list[DisciplineRead]
    total: int
    limit: int
    offset: int


class ScheduleEntryCreate(BaseModel):
    room_id: uuid.UUID
    discipline_id: uuid.UUID
    group_name: str = Field(min_length=2, max_length=80)
    teacher_name: str | None = Field(default=None, max_length=200)
    start_at: datetime
    end_at: datetime

    @field_validator("group_name", "teacher_name")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank")
        return stripped


class ScheduleEntryUpdate(BaseModel):
    room_id: uuid.UUID | None = None
    discipline_id: uuid.UUID | None = None
    group_name: str | None = Field(default=None, min_length=2, max_length=80)
    teacher_name: str | None = Field(default=None, max_length=200)
    start_at: datetime | None = None
    end_at: datetime | None = None

    @field_validator("group_name", "teacher_name")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Value must not be blank")
        return stripped

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> Self:
        if all(value is None for value in self.model_dump().values()):
            raise ValueError("At least one field must be provided")
        return self


class ScheduleEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    room_id: uuid.UUID
    discipline_id: uuid.UUID
    group_name: str
    teacher_name: str | None
    start_at: datetime
    end_at: datetime
    version: int
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ScheduleEntryPage(BaseModel):
    items: list[ScheduleEntryRead]
    total: int
    limit: int
    offset: int
