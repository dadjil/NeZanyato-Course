from datetime import UTC, datetime, timedelta

from catalog_helpers import (
    API_PREFIX,
    create_discipline,
    create_entry,
    create_room,
    find_schedule_event,
    get_outbox_events,
)
from httpx import AsyncClient
from nezanyato_common.kafka.events import ScheduleChange
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

FUTURE_START = datetime(2030, 1, 15, 10, 0, tzinfo=UTC)
FUTURE_END = datetime(2030, 1, 15, 12, 0, tzinfo=UTC)


async def test_schedule_endpoints_require_authentication(client: AsyncClient) -> None:
    response = await client.get(f"{API_PREFIX}/schedule")

    assert response.status_code == 401


async def test_admin_creates_schedule_entry_and_event(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    room = await create_room(admin_client)
    discipline = await create_discipline(admin_client)
    entry = await create_entry(
        admin_client,
        room_id=room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_START,
        end_at=FUTURE_END,
    )

    assert entry["version"] == 1
    assert entry["is_active"] is True

    _, key, event = find_schedule_event(
        await get_outbox_events(session_factory),
        ScheduleChange.CREATED,
    )
    assert key == room["id"]
    assert event.payload["entry_id"] == entry["id"]
    assert event.payload["room_id"] == room["id"]
    assert event.payload["discipline_id"] == discipline["id"]
    assert event.payload["operation"] == "created"


async def test_schedule_rejects_invalid_interval(admin_client: AsyncClient) -> None:
    room = await create_room(admin_client)
    discipline = await create_discipline(admin_client)
    response = await admin_client.post(
        f"{API_PREFIX}/schedule",
        json={
            "room_id": room["id"],
            "discipline_id": discipline["id"],
            "group_name": "IU5-31B",
            "start_at": FUTURE_END.isoformat(),
            "end_at": FUTURE_START.isoformat(),
        },
    )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_interval"


async def test_schedule_rejects_overlapping_entries(admin_client: AsyncClient) -> None:
    room = await create_room(admin_client)
    discipline = await create_discipline(admin_client)
    await create_entry(
        admin_client,
        room_id=room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_START,
        end_at=FUTURE_END,
    )
    response = await admin_client.post(
        f"{API_PREFIX}/schedule",
        json={
            "room_id": room["id"],
            "discipline_id": discipline["id"],
            "group_name": "IU5-32B",
            "start_at": (FUTURE_START + timedelta(hours=1)).isoformat(),
            "end_at": (FUTURE_END + timedelta(hours=1)).isoformat(),
        },
    )

    assert response.status_code == 409
    assert response.json()["code"] == "schedule_overlap"


async def test_schedule_update_increments_version_and_event(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    room = await create_room(admin_client)
    discipline = await create_discipline(admin_client)
    entry = await create_entry(
        admin_client,
        room_id=room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_START,
        end_at=FUTURE_END,
    )
    response = await admin_client.patch(
        f"{API_PREFIX}/schedule/{entry['id']}",
        json={
            "start_at": (FUTURE_END + timedelta(hours=1)).isoformat(),
            "end_at": (FUTURE_END + timedelta(hours=3)).isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json()["version"] == 2

    _, _, event = find_schedule_event(
        await get_outbox_events(session_factory),
        ScheduleChange.UPDATED,
    )
    assert event.payload["version"] == 2
    assert event.payload["entry_id"] == entry["id"]


async def test_schedule_cancel_hides_entry_and_event(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    room = await create_room(admin_client)
    discipline = await create_discipline(admin_client)
    entry = await create_entry(
        admin_client,
        room_id=room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_START,
        end_at=FUTURE_END,
    )
    response = await admin_client.delete(f"{API_PREFIX}/schedule/{entry['id']}")

    assert response.status_code == 204
    listing = await admin_client.get(
        f"{API_PREFIX}/schedule",
        params={"room_id": room["id"]},
    )
    assert listing.json()["total"] == 0

    _, _, event = find_schedule_event(
        await get_outbox_events(session_factory),
        ScheduleChange.CANCELLED,
    )
    assert event.payload["operation"] == "cancelled"
    assert event.payload["is_active"] is False


async def test_archive_room_cancels_future_schedule_entries(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    room = await create_room(admin_client)
    discipline = await create_discipline(admin_client)
    await create_entry(
        admin_client,
        room_id=room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_START,
        end_at=FUTURE_END,
    )

    response = await admin_client.delete(f"{API_PREFIX}/rooms/{room['id']}")
    assert response.status_code == 204

    _, _, event = find_schedule_event(
        await get_outbox_events(session_factory),
        ScheduleChange.CANCELLED,
    )
    assert event.payload["room_id"] == room["id"]


async def test_discipline_with_future_entries_cannot_be_archived(
    admin_client: AsyncClient,
) -> None:
    room = await create_room(admin_client)
    discipline = await create_discipline(admin_client)
    await create_entry(
        admin_client,
        room_id=room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_START,
        end_at=FUTURE_END,
    )

    response = await admin_client.delete(f"{API_PREFIX}/disciplines/{discipline['id']}")

    assert response.status_code == 409
    assert response.json()["code"] == "discipline_in_use"


async def test_availability_excludes_rooms_with_schedule_entries(
    admin_client: AsyncClient,
) -> None:
    busy_room = await create_room(admin_client, name="busy")
    free_room = await create_room(admin_client, name="free")
    discipline = await create_discipline(admin_client)
    await create_entry(
        admin_client,
        room_id=busy_room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_START,
        end_at=FUTURE_END,
    )

    response = await admin_client.get(
        f"{API_PREFIX}/rooms/available",
        params={
            "start_at": (FUTURE_START + timedelta(minutes=30)).isoformat(),
            "end_at": (FUTURE_END - timedelta(minutes=30)).isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["id"] == free_room["id"]

    outside = await admin_client.get(
        f"{API_PREFIX}/rooms/available",
        params={
            "start_at": (FUTURE_END + timedelta(hours=1)).isoformat(),
            "end_at": (FUTURE_END + timedelta(hours=2)).isoformat(),
        },
    )
    assert outside.json()["total"] == 2


async def test_availability_rejects_invalid_interval(admin_client: AsyncClient) -> None:
    response = await admin_client.get(
        f"{API_PREFIX}/rooms/available",
        params={
            "start_at": FUTURE_END.isoformat(),
            "end_at": FUTURE_START.isoformat(),
        },
    )

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_interval"


async def test_schedule_listing_filters(admin_client: AsyncClient) -> None:
    first_room = await create_room(admin_client, name="first")
    second_room = await create_room(admin_client, name="second")
    discipline = await create_discipline(admin_client)
    await create_entry(
        admin_client,
        room_id=first_room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_START,
        end_at=FUTURE_END,
    )
    await create_entry(
        admin_client,
        room_id=second_room["id"],
        discipline_id=discipline["id"],
        start_at=FUTURE_END,
        end_at=FUTURE_END + timedelta(hours=1),
    )

    response = await admin_client.get(
        f"{API_PREFIX}/schedule",
        params={
            "room_id": first_room["id"],
            "from_at": (FUTURE_START + timedelta(minutes=30)).isoformat(),
            "to_at": FUTURE_END.isoformat(),
        },
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["room_id"] == first_room["id"]
