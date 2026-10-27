import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from nezanyato_common.db import create_engine, create_session_factory
from nezanyato_common.kafka.outbox import OutboxDispatcher
from nezanyato_common.kafka.producer import KafkaEventPublisher
from nezanyato_common.web.app import create_app
from nezanyato_common.web.errors import problem_response
from nezanyato_common.web.health import HealthCheck
from redis.asyncio import Redis
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from auth_service.api.auth import build_auth_router
from auth_service.api.users import build_users_router
from auth_service.config import Settings
from auth_service.rate_limit import get_client_ip


def _rate_limit_handler(request: Request, exc: Exception) -> JSONResponse:
    del exc
    return problem_response(
        request,
        status_code=HTTPStatus.TOO_MANY_REQUESTS,
        title="Too Many Requests",
        detail="Rate limit exceeded",
        code="rate_limited",
        headers={"Retry-After": "60"},
    )


def build_app(
    settings: Settings | None = None,
    *,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
) -> FastAPI:
    settings = settings or Settings()

    engine = None
    if session_factory is None:
        engine = create_engine(str(settings.database_url))
        session_factory = create_session_factory(engine)

    redis: Redis | None = None
    if settings.rate_limit_enabled:
        redis = Redis.from_url(settings.redis_url, decode_responses=True)

    limiter = Limiter(
        key_func=get_client_ip,
        storage_uri=settings.redis_url if settings.rate_limit_enabled else "memory://",
        enabled=settings.rate_limit_enabled,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        publisher = KafkaEventPublisher(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            client_id=settings.service_name,
        )
        await publisher.start()
        dispatcher = OutboxDispatcher(
            session_factory=session_factory,
            publisher=publisher,
        )
        stop_event = asyncio.Event()
        dispatcher_task = asyncio.create_task(
            dispatcher.run(stop_event),
            name="outbox-dispatcher",
        )
        try:
            yield
        finally:
            stop_event.set()
            await dispatcher_task
            await publisher.stop()
            if redis is not None:
                await redis.aclose()
            if engine is not None:
                await engine.dispose()

    async def check_db() -> None:
        async with session_factory() as session:
            await session.execute(text("SELECT 1"))

    checks: list[HealthCheck] = [check_db]
    if redis is not None:

        async def check_redis() -> None:
            await redis.ping()

        checks.append(check_redis)

    app = create_app(
        settings=settings,
        routers=[build_auth_router(limiter), build_users_router()],
        readiness_checks=checks,
        lifespan=lifespan,
    )
    app.state.limiter = limiter
    app.state.session_factory = session_factory
    app.state.redis = redis
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)
    return app


app = build_app()
