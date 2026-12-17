import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from nezanyato_common.db import create_engine, create_session_factory
from nezanyato_common.kafka.outbox import OutboxDispatcher
from nezanyato_common.kafka.producer import EventPublisher, KafkaEventPublisher
from nezanyato_common.web.app import create_app
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from notification_service.api.notifications import router as notifications_router
from notification_service.config import Settings
from notification_service.kafka import consume_booking_events


def build_app(
    settings: Settings | None = None,
    *,
    session_factory: async_sessionmaker[AsyncSession] | None = None,
    publisher: EventPublisher | None = None,
) -> FastAPI:
    settings = settings or Settings()

    engine = None
    if session_factory is None:
        engine = create_engine(str(settings.database_url))
        session_factory = create_session_factory(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        active_publisher = publisher or KafkaEventPublisher(
            bootstrap_servers=settings.kafka_bootstrap_servers,
            client_id=settings.service_name,
        )
        await active_publisher.start()
        dispatcher = OutboxDispatcher(
            session_factory=session_factory,
            publisher=active_publisher,
        )
        stop_event = asyncio.Event()
        dispatcher_task = asyncio.create_task(
            dispatcher.run(stop_event),
            name="outbox-dispatcher",
        )
        booking_consumer_task = asyncio.create_task(
            consume_booking_events(
                session_factory=session_factory,
                bootstrap_servers=settings.kafka_bootstrap_servers,
                stop_event=stop_event,
                settings=settings,
            ),
            name="booking-event-consumer",
        )
        try:
            yield
        finally:
            stop_event.set()
            await dispatcher_task
            await booking_consumer_task
            await active_publisher.stop()
            if engine is not None:
                await engine.dispose()

    async def check_db() -> None:
        async with session_factory() as session:
            await session.execute(text("SELECT 1"))

    app = create_app(
        settings=settings,
        routers=[notifications_router],
        readiness_checks=[check_db],
        lifespan=lifespan,
    )
    app.state.session_factory = session_factory
    return app


app = build_app()
