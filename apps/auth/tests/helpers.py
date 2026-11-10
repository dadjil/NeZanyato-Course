from auth_service.models import User
from httpx import AsyncClient, Response
from nezanyato_common.security import Role
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

PASSWORD = "correct-horse-battery-staple"
EMAIL = "student@example.com"


async def register(
    client: AsyncClient,
    *,
    email: str = EMAIL,
    password: str = PASSWORD,
    full_name: str = "Test Student",
) -> Response:
    return await client.post(
        "/api/auth/register",
        json={"email": email, "password": password, "full_name": full_name},
    )


async def login(
    client: AsyncClient,
    *,
    email: str = EMAIL,
    password: str = PASSWORD,
) -> Response:
    return await client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )


async def csrf_headers(client: AsyncClient) -> dict[str, str]:
    response = await client.get("/api/auth/csrf")
    token = response.json()["csrf_token"]
    return {"X-CSRF-Token": token}


async def promote_to_admin(
    session_factory: async_sessionmaker[AsyncSession],
    email: str,
) -> None:
    async with session_factory() as session:
        user = await session.scalar(select(User).where(User.email == email))
        assert user is not None
        user.role = Role.ADMIN
        await session.commit()
