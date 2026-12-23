import uuid
from datetime import UTC, datetime, timedelta

from booking_helpers import (
    API_PREFIX,
    booking_payload,
    create_booking,
    find_event,
    get_outbox_events,
)
from httpx import AsyncClient
from nezanyato_common.kafka.events import EventType
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def test_bookings_require_authentication(
    client: AsyncClient,
    student_client: AsyncClient,
) -> None:
    anonymous = await client.get(f"{API_PREFIX}/bookings")
    authenticated = await student_client.get(f"{API_PREFIX}/bookings")

    assert anonymous.status_code == 401
    assert authenticated.status_code == 200
    assert authenticated.json()["items"] == []
    assert authenticated.json()["total"] == 0


async def test_mutations_require_csrf(student_client_without_csrf: AsyncClient) -> None:
    response = await student_client_without_csrf.post(
        f"{API_PREFIX}/bookings",
        json=booking_payload(),
    )

    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"


async def test_create_booking_publishes_outbox_event(
    student_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    payload = booking_payload(group_name="IU5-31B")
    response = await student_client.post(f"{API_PREFIX}/bookings", json=payload)

    assert response.status_code == 201, response.text
    booking = response.json()
    assert booking["status"] == "confirmed"
    assert booking["is_active"] is True
    assert booking["group_name"] == "IU5-31B"

    fetched = await student_client.get(f"{API_PREFIX}/bookings/{booking['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["id"] == booking["id"]

    topic, key, event = find_event(
        await get_outbox_events(session_factory),
        EventType.BOOKING_CREATED,
    )
    assert topic == "nezanyato.booking.events.v1"
    assert key == booking["id"]
    assert event.payload["room_id"] == payload["room_id"]
    assert event.payload["group_name"] == "IU5-31B"


async def test_invalid_interval_is_rejected(student_client: AsyncClient) -> None:
    start = datetime.now(UTC) + timedelta(days=2)
    response = await student_client.post(
        f"{API_PREFIX}/bookings",
        json=booking_payload(start_at=start, end_at=start),
    )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_interval"


async def test_overlapping_booking_is_rejected(student_client: AsyncClient) -> None:
    room_id = uuid.uuid4()
    start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=3)
    first = await create_booking(
        student_client,
        room_id=room_id,
        start_at=start,
        end_at=start + timedelta(hours=2),
    )
    assert first["status"] == "confirmed"

    response = await student_client.post(
        f"{API_PREFIX}/bookings",
        json=booking_payload(
            room_id=room_id,
            start_at=start + timedelta(hours=1),
            end_at=start + timedelta(hours=3),
        ),
    )

    assert response.status_code == 409
    assert response.json()["code"] == "booking_overlap"


async def test_idempotency_key_returns_existing_booking(student_client: AsyncClient) -> None:
    key = f"idem-{uuid.uuid4().hex}"
    payload = booking_payload(idempotency_key=key)
    first = await student_client.post(f"{API_PREFIX}/bookings", json=payload)
    second = await student_client.post(f"{API_PREFIX}/bookings", json=payload)

    assert first.status_code == 201
    assert second.status_code == 201
    assert second.json()["id"] == first.json()["id"]

    listing = await student_client.get(f"{API_PREFIX}/bookings")
    assert listing.json()["total"] == 1


async def test_cancel_booking_publishes_event(
    student_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    booking = await create_booking(student_client)
    response = await student_client.patch(
        f"{API_PREFIX}/bookings/{booking['id']}/cancel",
        json={"reason": "Schedule changed"},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "cancelled"
    assert response.json()["is_active"] is False
    assert response.json()["cancel_reason"] == "Schedule changed"
    assert (await student_client.get(f"{API_PREFIX}/bookings/{booking['id']}")).status_code == 404

    _, key, event = find_event(
        await get_outbox_events(session_factory),
        EventType.BOOKING_CANCELLED,
    )
    assert key == booking["id"]
    assert event.payload["cancel_reason"] == "Schedule changed"


async def test_reschedule_booking_and_conflict_check(
    student_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    room_id = uuid.uuid4()
    start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=4)
    first = await create_booking(
        student_client,
        room_id=room_id,
        start_at=start,
        end_at=start + timedelta(hours=1),
    )
    await create_booking(
        student_client,
        room_id=room_id,
        start_at=start + timedelta(hours=2),
        end_at=start + timedelta(hours=3),
    )

    conflict = await student_client.patch(
        f"{API_PREFIX}/bookings/{first['id']}/reschedule",
        json={
            "new_start_at": (start + timedelta(hours=1, minutes=30)).isoformat(),
            "new_end_at": (start + timedelta(hours=2, minutes=30)).isoformat(),
        },
    )
    assert conflict.status_code == 409
    assert conflict.json()["code"] == "booking_overlap"

    new_start = start + timedelta(hours=5)
    new_end = new_start + timedelta(hours=1)
    response = await student_client.patch(
        f"{API_PREFIX}/bookings/{first['id']}/reschedule",
        json={"new_start_at": new_start.isoformat(), "new_end_at": new_end.isoformat()},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "rescheduled"
    returned_start = datetime.fromisoformat(response.json()["start_at"])
    if returned_start.tzinfo is None:
        returned_start = returned_start.replace(tzinfo=UTC)
    assert returned_start == new_start

    _, key, event = find_event(
        await get_outbox_events(session_factory),
        EventType.BOOKING_RESCHEDULED,
    )
    assert key == first["id"]
    assert event.payload["new_start_at"] == new_start.isoformat()


async def test_list_filters_and_pagination(student_client: AsyncClient) -> None:
    room_id = uuid.uuid4()
    discipline_id = uuid.uuid4()
    start = datetime.now(UTC).replace(microsecond=0) + timedelta(days=5)
    await create_booking(
        student_client,
        room_id=room_id,
        discipline_id=discipline_id,
        start_at=start,
        end_at=start + timedelta(hours=1),
    )
    await create_booking(
        student_client,
        room_id=uuid.uuid4(),
        start_at=start + timedelta(hours=1),
        end_at=start + timedelta(hours=2),
    )

    response = await student_client.get(
        f"{API_PREFIX}/bookings",
        params={"room_id": str(room_id), "discipline_id": str(discipline_id), "limit": 1},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["room_id"] == str(room_id)
    assert response.json()["limit"] == 1


async def test_missing_booking_returns_not_found(student_client: AsyncClient) -> None:
    response = await student_client.get(f"{API_PREFIX}/bookings/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["code"] == "booking_not_found"
