from collections.abc import Sequence

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.types import Lifespan

from nezanyato_common.config import BaseServiceSettings
from nezanyato_common.logging import configure_logging
from nezanyato_common.web.errors import install_exception_handlers
from nezanyato_common.web.health import HealthCheck, build_health_router
from nezanyato_common.web.metrics import setup_metrics
from nezanyato_common.web.middleware import RequestContextMiddleware, SecurityHeadersMiddleware


def create_app(
    *,
    settings: BaseServiceSettings,
    routers: Sequence[APIRouter] = (),
    readiness_checks: Sequence[HealthCheck] = (),
    lifespan: Lifespan[FastAPI] | None = None,
) -> FastAPI:
    configure_logging(settings)

    prefix = settings.api_prefix.rstrip("/")
    docs_url = f"{prefix}/docs" if settings.docs_enabled else None
    openapi_url = f"{prefix}/openapi.json" if settings.docs_enabled else None

    app = FastAPI(
        title=settings.service_name,
        version=settings.service_version,
        docs_url=docs_url,
        redoc_url=None,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )
    app.state.settings = settings

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["X-Request-ID", "X-Response-Time-Ms"],
        )

    install_exception_handlers(app)
    app.include_router(build_health_router(readiness_checks))
    for router in routers:
        app.include_router(router, prefix=prefix)

    setup_metrics(app, enabled=settings.metrics_enabled)
    return app
