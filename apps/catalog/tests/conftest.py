import uuid
from collections.abc import AsyncIterator

import pytest
from _catalog_test_env import TEST_CSRF_TOKEN, TEST_JWT_ISSUER, TEST_JWT_SECRET
from catalog_service.config import Settings
from catalog_service.main import build_app
from catalog_service.models import Discipline, Room, ScheduleEntry
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from nezanyato_common.db import create_session_factory
from nezanyato_common.db.base import Base
from nezanyato_common.kafka.events import EventEnvelope
from nezanyato_common.kafka.outbox import OutboxMessage
from nezanyato_common.security import (
    CSRF_COOKIE_NAME,
    CSRF_HEADER_NAME,
    Role,
    create_access_token,
)
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool


class RecordingPublisher:
    def __init__(self) -> None:
        self.published: list[tuple[str, str, EventEnvelope]] = []

    async def start(self) -> None:
        return None

    async def publish(self, topic: str, key: str, event: EventEnvelope) -> None:
        self.published.append((topic, key, event))

    async def stop(self) -> None:
        return None


@pytest.fixture
async def engine() -> AsyncIterator[AsyncEngine]:
    engine = create_async_engine(
        "sqlite+aiosqlite://",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield engine
    await engine.dispose()


@pytest.fixture
def session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return create_session_factory(engine)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        environment="test",
        database_url="postgresql+asyncpg://catalog:catalog@localhost:5432/catalog",
        jwt_secret=TEST_JWT_SECRET,
        jwt_issuer=TEST_JWT_ISSUER,
        kafka_bootstrap_servers="localhost:9092",
    )


@pytest.fixture
def publisher() -> RecordingPublisher:
    return RecordingPublisher()


@pytest.fixture
def app(
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
    publisher: RecordingPublisher,
) -> FastAPI:
    return build_app(
        settings,
        session_factory=session_factory,
        publisher=publisher,
    )


def _auth_headers(settings: Settings, role: Role) -> dict[str, str]:
    token, _ = create_access_token(
        user_id=uuid.uuid4(),
        role=role,
        secret=settings.jwt_secret.get_secret_value(),
        issuer=settings.jwt_issuer,
        ttl_seconds=900,
    )
    return {
        "Authorization": f"Bearer {token}",
        CSRF_HEADER_NAME: TEST_CSRF_TOKEN,
    }


def _make_client(
    app: FastAPI,
    headers: dict[str, str] | None = None,
    *,
    with_csrf: bool = True,
) -> AsyncClient:
    cookies = {CSRF_COOKIE_NAME: TEST_CSRF_TOKEN} if with_csrf else {}
    return AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://catalog.test",
        headers=headers,
        cookies=cookies,
    )


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    async with _make_client(app) as http_client:
        yield http_client


@pytest.fixture
async def student_client(app: FastAPI, settings: Settings) -> AsyncIterator[AsyncClient]:
    async with _make_client(app, _auth_headers(settings, Role.STUDENT)) as http_client:
        yield http_client


@pytest.fixture
async def admin_client(app: FastAPI, settings: Settings) -> AsyncIterator[AsyncClient]:
    async with _make_client(app, _auth_headers(settings, Role.ADMIN)) as http_client:
        yield http_client


@pytest.fixture
async def admin_client_without_csrf(
    app: FastAPI,
    settings: Settings,
) -> AsyncIterator[AsyncClient]:
    headers = _auth_headers(settings, Role.ADMIN)
    async with _make_client(
        app,
        {key: value for key, value in headers.items() if key != CSRF_HEADER_NAME},
    ) as http_client:
        yield http_client


_ = (Discipline, Room, ScheduleEntry, OutboxMessage)
