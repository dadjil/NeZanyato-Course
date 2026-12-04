from catalog_helpers import API_PREFIX, create_discipline, find_event, get_outbox_events
from httpx import AsyncClient
from nezanyato_common.kafka.events import EventType
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def test_discipline_endpoints_require_authentication(client: AsyncClient) -> None:
    response = await client.get(f"{API_PREFIX}/disciplines")

    assert response.status_code == 401


async def test_admin_creates_discipline_and_outbox_event(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    created = await create_discipline(admin_client, code="math101", title="Mathematics")

    assert created["code"] == "MATH101"
    assert created["is_active"] is True

    _, key, event = find_event(
        await get_outbox_events(session_factory),
        EventType.DISCIPLINE_CREATED,
    )
    assert key == created["id"]
    assert event.payload["code"] == "MATH101"
    assert event.payload["title"] == "Mathematics"


async def test_duplicate_discipline_code_is_rejected(admin_client: AsyncClient) -> None:
    created = await create_discipline(admin_client, code="phys200")
    response = await admin_client.post(
        f"{API_PREFIX}/disciplines",
        json={"code": "phys200", "title": "Physics"},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "discipline_conflict"
    assert created["code"] == "PHYS200"


async def test_discipline_update_and_archive(
    admin_client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    created = await create_discipline(admin_client, code="chem300")
    updated = await admin_client.patch(
        f"{API_PREFIX}/disciplines/{created['id']}",
        json={"title": "Organic Chemistry"},
    )

    assert updated.status_code == 200
    assert updated.json()["title"] == "Organic Chemistry"

    archived = await admin_client.delete(f"{API_PREFIX}/disciplines/{created['id']}")
    assert archived.status_code == 204
    assert (await admin_client.get(f"{API_PREFIX}/disciplines/{created['id']}")).status_code == 404

    events = await get_outbox_events(session_factory)
    _, _, update_event = find_event(events, EventType.DISCIPLINE_UPDATED)
    _, _, archive_event = find_event(events, EventType.DISCIPLINE_ARCHIVED)
    assert update_event.payload["title"] == "Organic Chemistry"
    assert archive_event.payload["is_active"] is False


async def test_discipline_search(admin_client: AsyncClient) -> None:
    await create_discipline(admin_client, code="hist100", title="History")
    await create_discipline(admin_client, code="law100", title="Law")

    response = await admin_client.get(
        f"{API_PREFIX}/disciplines",
        params={"query": "hist"},
    )

    assert response.status_code == 200
    assert response.json()["total"] == 1
    assert response.json()["items"][0]["code"] == "HIST100"
