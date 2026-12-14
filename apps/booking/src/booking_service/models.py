import uuid
from datetime import datetime

from nezanyato_common.db.base import Base, TimestampMixin
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Integer,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column


class Booking(Base, TimestampMixin):
    __tablename__ = "bookings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    room_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    user_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    discipline_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    group_name: Mapped[str] = mapped_column(String(80), nullable=False)
    teacher_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="confirmed")
    cancel_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(
        String(255), nullable=True, unique=True, index=True
    )
    version: Mapped[int] = mapped_column(Integer, default=1, server_default="1", nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )

    __table_args__ = (
        CheckConstraint(
            "start_at < end_at",
            name="ck_bookings_time_order",
        ),
        CheckConstraint(
            "status IN ('confirmed', 'cancelled', 'rescheduled')",
            name="ck_bookings_status",
        ),
    )

    def cancel(self, *, reason: str | None = None) -> None:
        self.status = "cancelled"
        self.cancel_reason = reason
        self.is_active = False
        self.version += 1

    def reschedule(self, *, new_start_at: datetime, new_end_at: datetime) -> None:
        self.start_at = new_start_at
        self.end_at = new_end_at
        self.status = "rescheduled"
        self.version += 1
