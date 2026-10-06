from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from nezanyato_common.db.engine import create_engine, create_session_factory
from nezanyato_common.db.health import check_database
from nezanyato_common.web.app import create_app

from catalog_service.config import Settings


def build_app() -> FastAPI:
    settings = Settings()
    engine = create_engine(str(settings.database_url))
    session_factory = create_session_factory(engine)

    async def check_db() -> None:
        await check_database(engine)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await engine.dispose()

    app = create_app(
        settings=settings,
        readiness_checks=[check_db],
        lifespan=lifespan,
    )
    app.state.engine = engine
    app.state.session_factory = session_factory
    return app


app = build_app()
