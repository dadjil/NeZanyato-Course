import os

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault(
    "AUTH_DATABASE_URL",
    "postgresql+asyncpg://auth:auth@localhost:5432/auth",
)
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
os.environ.setdefault("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092")
os.environ.setdefault("JWT_SECRET", "test-only-jwt-secret-with-at-least-32-characters")

from collections.abc import AsyncIterator

import pytest
from auth_service.config import Settings
from auth_service.main import build_app
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from nezanyato_common.db import create_session_factory
from nezanyato_common.db.base import Base
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

TEST_JWT_SECRET = "test-only-jwt-secret-with-at-least-32-characters"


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
        rate_limit_enabled=False,
        cookie_secure=False,
        jwt_secret=TEST_JWT_SECRET,
    )


@pytest.fixture
def app(settings: Settings, session_factory: async_sessionmaker[AsyncSession]) -> FastAPI:
    return build_app(settings, session_factory=session_factory)


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://auth.test") as client:
        yield client


@pytest.fixture
async def anonymous_client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://auth.test") as client:
        yield client
