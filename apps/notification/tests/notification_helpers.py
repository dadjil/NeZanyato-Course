from typing import Any

from httpx import AsyncClient

API_PREFIX = "/api/notifications"


async def create_notification(
    client: AsyncClient,
    *,
    user_id: str,
    title: str = "Booking reminder",
    body: str = "Room 101 at 10:00",
    notification_type: str = "reminder",
) -> dict[str, Any]:
    response = await client.post(
        f"{API_PREFIX}",
        json={
            "user_id": user_id,
            "title": title,
            "body": body,
            "type": notification_type,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()
