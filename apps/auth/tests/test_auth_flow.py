from datetime import UTC, datetime, timedelta

from auth_service.models import RefreshSession
from helpers import EMAIL, PASSWORD, csrf_headers, login, promote_to_admin, register
from httpx import ASGITransport, AsyncClient
from nezanyato_common.kafka.outbox import OutboxMessage
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker


async def test_register_sets_cookies_and_returns_public_user(client: AsyncClient) -> None:
    response = await register(client)

    assert response.status_code == 201
    body = response.json()
    assert body["email"] == EMAIL
    assert body["role"] == "student"
    assert body["is_active"] is True
    assert "hashed_password" not in body

    set_cookies = response.headers.get_list("set-cookie")
    assert any("nz_access=" in value and "HttpOnly" in value for value in set_cookies)
    assert any("nz_refresh=" in value and "HttpOnly" in value for value in set_cookies)
    assert any("nz_csrf=" in value and "HttpOnly" not in value for value in set_cookies)

    me = await client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == EMAIL


async def test_register_normalizes_email(client: AsyncClient) -> None:
    response = await register(client, email="Student@Example.COM")

    assert response.status_code == 201
    assert response.json()["email"] == "student@example.com"
    assert (await login(client, email="student@example.com")).status_code == 200


async def test_duplicate_email_is_conflict(client: AsyncClient) -> None:
    assert (await register(client)).status_code == 201
    response = await register(client)

    assert response.status_code == 409
    assert response.json()["code"] == "email_taken"


async def test_weak_password_is_rejected(client: AsyncClient) -> None:
    response = await register(client, password="short")

    assert response.status_code == 422
    assert response.json()["code"] == "validation_error"


async def test_login_with_wrong_password_is_unauthorized(client: AsyncClient) -> None:
    assert (await register(client)).status_code == 201
    response = await login(client, password="wrong-password-long-enough")

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


async def test_login_with_unknown_email_is_unauthorized(client: AsyncClient) -> None:
    response = await login(client, email="unknown@example.com")

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


async def test_login_disabled_account_is_forbidden(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    await register(client)
    await promote_to_admin(session_factory, EMAIL)
    await login(client)

    created = await client.post(
        "/api/auth/users",
        json={
            "email": "disabled@example.com",
            "password": PASSWORD,
            "full_name": "Disabled User",
        },
    )
    assert created.status_code == 201
    user_id = created.json()["id"]

    deactivation = await client.patch(
        f"/api/auth/users/{user_id}",
        json={"is_active": False},
    )
    assert deactivation.status_code == 200

    response = await login(client, email="disabled@example.com")
    assert response.status_code == 403
    assert response.json()["code"] == "account_disabled"


async def test_access_token_is_accepted_in_authorization_header(
    client: AsyncClient,
    anonymous_client: AsyncClient,
) -> None:
    assert (await register(client)).status_code == 201
    access_token = client.cookies.get("nz_access")
    assert access_token is not None

    response = await anonymous_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == EMAIL


async def test_me_requires_authentication(anonymous_client: AsyncClient) -> None:
    response = await anonymous_client.get("/api/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


async def test_refresh_rotates_tokens(client: AsyncClient) -> None:
    assert (await register(client)).status_code == 201
    old_refresh = client.cookies.get("nz_refresh")
    assert old_refresh is not None

    response = await client.post(
        "/api/auth/refresh",
        headers=await csrf_headers(client),
    )

    assert response.status_code == 200
    new_refresh = client.cookies.get("nz_refresh")
    assert new_refresh is not None
    assert new_refresh != old_refresh


async def test_refresh_requires_csrf_token(client: AsyncClient) -> None:
    assert (await register(client)).status_code == 201

    response = await client.post("/api/auth/refresh")

    assert response.status_code == 403
    assert response.json()["code"] == "csrf_failed"


async def test_refresh_reuse_revokes_whole_family(
    client: AsyncClient,
    app,
) -> None:
    assert (await register(client)).status_code == 201
    old_refresh = client.cookies.get("nz_refresh")
    assert old_refresh is not None
    headers = await csrf_headers(client)

    first_rotation = await client.post("/api/auth/refresh", headers=headers)
    assert first_rotation.status_code == 200
    new_refresh = client.cookies.get("nz_refresh")
    assert new_refresh is not None

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://auth.test",
    ) as rogue:
        rogue.cookies.set("nz_refresh", old_refresh, path="/api/auth")
        csrf = (await rogue.get("/api/auth/csrf")).json()["csrf_token"]
        reuse = await rogue.post(
            "/api/auth/refresh",
            headers={"X-CSRF-Token": csrf},
        )
    assert reuse.status_code == 401
    assert reuse.json()["code"] == "refresh_token_reuse"

    after_reuse = await client.post(
        "/api/auth/refresh",
        headers=await csrf_headers(client),
    )
    assert after_reuse.status_code == 401
    assert after_reuse.json()["code"] == "refresh_token_reuse"


async def test_expired_refresh_token_is_rejected(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    assert (await register(client)).status_code == 201
    async with session_factory() as session:
        await session.execute(
            update(RefreshSession).values(
                expires_at=datetime.now(UTC) - timedelta(seconds=1),
            ),
        )
        await session.commit()

    response = await client.post(
        "/api/auth/refresh",
        headers=await csrf_headers(client),
    )

    assert response.status_code == 401
    assert response.json()["code"] == "refresh_token_expired"


async def test_logout_clears_cookies_and_revokes_refresh(client: AsyncClient) -> None:
    assert (await register(client)).status_code == 201

    response = await client.post(
        "/api/auth/logout",
        headers=await csrf_headers(client),
    )

    assert response.status_code == 204
    assert client.cookies.get("nz_access") is None
    assert client.cookies.get("nz_refresh") is None

    refresh = await client.post(
        "/api/auth/refresh",
        headers=await csrf_headers(client),
    )
    assert refresh.status_code == 401
    assert refresh.json()["code"] == "refresh_token_missing"


async def test_registration_writes_outbox_event(
    client: AsyncClient,
    session_factory: async_sessionmaker[AsyncSession],
) -> None:
    assert (await register(client)).status_code == 201

    async with session_factory() as session:
        messages = list((await session.scalars(select(OutboxMessage))).all())

    assert len(messages) == 1
    assert messages[0].topic == "nezanyato.user.events.v1"
    assert messages[0].payload["event_type"] == "user.registered"
    assert messages[0].payload["payload"]["email"] == EMAIL


async def test_jwt_secret_is_not_exposed_in_openapi(client: AsyncClient) -> None:
    assert (await register(client)).status_code == 201

    response = await client.get("/api/auth/openapi.json")

    assert response.status_code == 200
    assert "test-only-jwt-secret-with-at-least-32-characters" not in response.text
