"""Create bookings table.

Revision ID: 0001_booking_initial
Revises: Create Date: 2026-12-14 14:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_booking_initial"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "bookings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("discipline_id", sa.Uuid(), nullable=False),
        sa.Column("group_name", sa.String(length=80), nullable=False),
        sa.Column("teacher_name", sa.String(length=200), nullable=True),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="confirmed"),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=255), nullable=True, unique=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            onupdate=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("start_at < end_at", name="ck_bookings_time_order"),
        sa.CheckConstraint(
            "status IN ('confirmed', 'cancelled', 'rescheduled')", name="ck_bookings_status"
        ),
        sa.PrimaryKeyConstraint("id", name="pk_bookings"),
        sa.UniqueConstraint(
            "idempotency_key",
            name="uq_bookings_idempotency_key",
            condition=sa.text("idempotency_key IS NOT NULL"),
        ),
    )
    op.create_index(
        "ix_bookings_room_id_active",
        "bookings",
        ["room_id", "is_active"],
    )
    op.create_index(
        "ix_bookings_user_id_active",
        "bookings",
        ["user_id", "is_active"],
    )
    op.create_index(
        "ix_bookings_start_at_end_at",
        "bookings",
        ["start_at", "end_at"],
    )
    op.create_index(
        "ix_bookings_status_active",
        "bookings",
        ["status", "is_active"],
    )
    op.create_extension("btree_gist")


def downgrade() -> None:
    op.drop_extension("btree_gist")
    op.drop_index("ix_bookings_status_active", table_name="bookings")
    op.drop_index("ix_bookings_start_at_end_at", table_name="bookings")
    op.drop_index("ix_bookings_user_id_active", table_name="bookings")
    op.drop_index("ix_bookings_room_id_active", table_name="bookings")
    op.drop_table("bookings")
