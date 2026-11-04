import uuid

from auth_service.models import User
from helpers import EMAIL, PASSWORD, login, promote_to_admin, register
from httpx import AsyncClient
from nezanyato_common.kafka.outbox import OutboxMessage
from nezanyato_common.security import Role
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def make_admin(client: AsyncClient, session_factory: async_sessionmaker[AsyncSession]) -> str:
    registered = await register(client)
    user_id = registered.json()["id"]
    await promote_to_admin(session_factory, EMAIL)
    logged_in = await login(client)
    assert logged_in.status_code == 200
    return str(user_id)


async def test_student_cannot_list_users(client: AsyncClient) -> None:
    assert (await register(client)).status_code == 201

    response = await client.get("/api/auth/users")

    assert response.status_code == 403
    assert response.json()["code"] == "forbidden"


async def test_admin_can_list_and_filter_users(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await make_admin(client, session_factory)

    response = await client.get("/api/auth/users", params={"query": "student", "limit": 5})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["email"] == EMAIL
    assert body["items"][0]["role"] == "admin"


async def test_admin_can_create_teacher(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await make_admin(client, session_factory)

    response = await client.post(
        "/api/auth/users",
        json={
            "email": "teacher@example.com",
            "password": PASSWORD,
            "full_name": "Test Teacher",
            "role": "teacher",
        },
    )

    assert response.status_code == 201
    assert response.json()["role"] == "teacher"
    assert response.json()["email"] == "teacher@example.com"


async def test_admin_can_change_role_and_reactivate(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await make_admin(client, session_factory)
    created = await client.post(
        "/api/auth/users",
        json={
            "email": "target@example.com",
            "password": PASSWORD,
            "full_name": "Target User",
        },
    )
    assert created.status_code == 201
    student_id = uuid.UUID(created.json()["id"])

    changed = await client.patch(
        f"/api/auth/users/{student_id}",
        json={"role": "teacher"},
    )
    assert changed.status_code == 200
    assert changed.json()["role"] == "teacher"

    deactivated = await client.patch(
        f"/api/auth/users/{student_id}",
        json={"is_active": False},
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["is_active"] is False

    reactivated = await client.patch(
        f"/api/auth/users/{student_id}",
        json={"is_active": True},
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True

    async with session_factory() as session:
        messages = list((await session.scalars(select(OutboxMessage))).all())
        user = await session.get(User, student_id)

    assert user is not None
    assert user.role == Role.TEACHER
    event_types = {message.payload["event_type"] for message in messages}
    assert "user.role_changed" in event_types
    assert "user.deactivated" in event_types
    assert "user.activated" in event_types


async def test_admin_cannot_demote_self(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    admin_id = await make_admin(client, session_factory)

    response = await client.patch(
        f"/api/auth/users/{admin_id}",
        json={"role": "student"},
    )

    assert response.status_code == 409
    assert response.json()["code"] == "self_update_forbidden"


async def test_get_unknown_user_returns_not_found(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await make_admin(client, session_factory)

    response = await client.get(f"/api/auth/users/{uuid.uuid4()}")

    assert response.status_code == 404
    assert response.json()["code"] == "user_not_found"
