from catalog_helpers import API_PREFIX, create_room, find_event, get_outbox_events
from httpx import AsyncClient
from nezanyato_common.kafka.events import EventType
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def test_room_endpoints_require_authentication(
    client: AsyncClient,
    student_client: AsyncClient,
) -> None:
    anonymous = await client.get(f"{API_PREFIX}/rooms")
    authenticated = await student_client.get(f"{API_PREFIX}/rooms")

    assert anonymous.status_code == 401
    assert authenticated.status_code == 200
    assert authenticated.json()["items"] == []


async def test_student_cannot_create_room(student_client: AsyncClient) -> None:
    response = await student_client.post(
        f"{API_PREFIX}/rooms",
        json={
            "building": "Main building",
            "name": "101",
            "capacity": 30,
        },
    )

    assert response.status_code == 403
    assert response.json()["code"] == "forbidden"


async def test_mutations_require_csrf(admin_client_without_csrf: AsyncClient) -> None:
    response = await admin_client_without_csrf.post(
        f"{API_PREFIX}/rooms",
        json={"building": "Main building", "name": "101", "capacity": 30},
    )

    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"


async def test_admin_creates_room_and_outbox_event(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    room = await create_room(admin_client, name="201", capacity=45)

    assert room["name"] == "201"
    assert room["capacity"] == 45
    assert room["equipment"] == ["projector"]
    assert room["is_active"] is True

    events = await get_outbox_events(session_factory)
    topic, key, event = find_event(events, EventType.ROOM_CREATED)
    assert topic == "nezanyato.catalog.events.v1"
    assert key == room["id"]
    assert event.payload["room_id"] == room["id"]
    assert event.payload["building"] == "Main building"
    assert event.payload["capacity"] == 45


async def test_duplicate_room_name_is_rejected(admin_client: AsyncClient) -> None:
    first = await create_room(admin_client, name="301")
    response = await admin_client.post(
        f"{API_PREFIX}/rooms",
        json={"building": "Main building", "name": first["name"], "capacity": 30},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "room_conflict"


async def test_room_update_publishes_event(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    room = await create_room(admin_client, name="401")
    response = await admin_client.patch(
        f"{API_PREFIX}/rooms/{room['id']}",
        json={"capacity": 80, "equipment": ["projector", "whiteboard"]},
    )

    assert response.status_code == 200
    assert response.json()["capacity"] == 80
    assert response.json()["equipment"] == ["projector", "whiteboard"]

    _, key, event = find_event(
        await get_outbox_events(session_factory),
        EventType.ROOM_UPDATED,
    )
    assert key == room["id"]
    assert event.payload["capacity"] == 80


async def test_archive_room_hides_it_and_publishes_event(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    room = await create_room(admin_client, name="501")
    response = await admin_client.delete(f"{API_PREFIX}/rooms/{room['id']}")

    assert response.status_code == 204
    assert (await admin_client.get(f"{API_PREFIX}/rooms/{room['id']}")).status_code == 404

    listing = await admin_client.get(f"{API_PREFIX}/rooms")
    assert listing.json()["total"] == 0

    with_inactive = await admin_client.get(
        f"{API_PREFIX}/rooms",
        params={"include_inactive": True},
    )
    assert with_inactive.json()["total"] == 1
    assert with_inactive.json()["items"][0]["is_active"] is False

    _, key, event = find_event(
        await get_outbox_events(session_factory),
        EventType.ROOM_ARCHIVED,
    )
    assert key == room["id"]
    assert event.payload["is_active"] is False


async def test_room_filters_and_pagination(admin_client: AsyncClient) -> None:
    await create_room(admin_client, name="601", building="Main building", capacity=20)
    await create_room(admin_client, name="701", building="Annex", capacity=60)

    response = await admin_client.get(
        f"{API_PREFIX}/rooms",
        params={"building": "annex", "min_capacity": 30, "limit": 1},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["building"] == "Annex"
    assert response.json()["limit"] == 1
