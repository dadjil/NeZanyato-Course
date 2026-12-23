import uuid

from httpx import AsyncClient
from notification_helpers import API_PREFIX, create_notification


async def test_notifications_require_authentication(client: AsyncClient) -> None:
    response = await client.get(f"{API_PREFIX}")

    assert response.status_code == 401


async def test_only_admin_can_create_notification(student_client: AsyncClient) -> None:
    response = await student_client.post(
        f"{API_PREFIX}",
        json={
            "user_id": str(uuid.uuid4()),
            "title": "Reminder",
            "body": "Room 101",
        },
    )

    assert response.status_code == 403
    assert response.json()["code"] == "forbidden"


async def test_mutations_require_csrf(student_client_without_csrf: AsyncClient) -> None:
    response = await student_client_without_csrf.post(f"{API_PREFIX}/ical-token")

    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"


async def test_admin_creates_notification_and_user_reads_it(
    admin_client: AsyncClient,
    student_client: AsyncClient,
    student_user_id: uuid.UUID,
) -> None:
    created = await create_notification(
        admin_client,
        user_id=str(student_user_id),
        title="Booking confirmed",
        body="Room 101, 10:00",
    )

    assert created["title"] == "Booking confirmed"
    assert created["is_read"] is False
    assert created["type"] == "reminder"

    listing = await student_client.get(f"{API_PREFIX}")
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["id"] == created["id"]

    other_user_listing = await admin_client.get(f"{API_PREFIX}")
    assert other_user_listing.json()["total"] == 0


async def test_mark_notification_read(
    admin_client: AsyncClient,
    student_client: AsyncClient,
    student_user_id: uuid.UUID,
) -> None:
    created = await create_notification(admin_client, user_id=str(student_user_id))
    response = await student_client.patch(f"{API_PREFIX}/{created['id']}/read")

    assert response.status_code == 200
    assert response.json()["is_read"] is True
    assert response.json()["read_at"] is not None


async def test_user_cannot_mark_another_users_notification_read(
    admin_client: AsyncClient,
    student_client: AsyncClient,
) -> None:
    created = await create_notification(admin_client, user_id=str(uuid.uuid4()))
    response = await student_client.patch(f"{API_PREFIX}/{created['id']}/read")

    assert response.status_code == 404
    assert response.json()["code"] == "notification_not_found"


async def test_ical_token_lifecycle_and_feed(
    admin_client: AsyncClient,
    student_client: AsyncClient,
    student_user_id: uuid.UUID,
) -> None:
    missing = await student_client.get(f"{API_PREFIX}/ical-token")
    assert missing.status_code == 404
    assert missing.json()["code"] == "ical_token_not_found"

    created = await student_client.post(f"{API_PREFIX}/ical-token")
    assert created.status_code == 201
    token = created.json()["token"]
    assert created.json()["is_active"] is True

    repeated = await student_client.post(f"{API_PREFIX}/ical-token")
    assert repeated.status_code == 201
    assert repeated.json()["token"] == token

    fetched = await student_client.get(f"{API_PREFIX}/ical-token")
    assert fetched.status_code == 200
    assert fetched.json()["token"] == token

    await create_notification(
        admin_client,
        user_id=str(student_user_id),
        title="Meeting, room 101; bring laptop",
        body="Line 1\nLine 2",
        notification_type="reminder",
    )

    feed = await student_client.get(f"{API_PREFIX}/ical/{token}")
    assert feed.status_code == 200
    assert feed.headers["content-type"].startswith("text/calendar")
    assert "BEGIN:VCALENDAR" in feed.text
    assert "BEGIN:VEVENT" in feed.text
    assert "SUMMARY:Meeting\\, room 101\\; bring laptop" in feed.text
    assert "DESCRIPTION:Line 1\\nLine 2" in feed.text

    invalid = await student_client.get(f"{API_PREFIX}/ical/unknown-token")
    assert invalid.status_code == 404
    assert invalid.json()["code"] == "ical_token_not_found"
