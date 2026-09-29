import asyncio
from collections.abc import Awaitable, Callable, Sequence
from http import HTTPStatus

from fastapi import APIRouter, Response

HealthCheck = Callable[[], Awaitable[None]]


def build_health_router(
    checks: Sequence[HealthCheck] = (),
    *,
    timeout_seconds: float = 5.0,
) -> APIRouter:
    router = APIRouter(tags=["health"])

    @router.get("/healthz", include_in_schema=False)
    async def liveness() -> dict[str, str]:
        return {"status": "ok"}

    @router.get("/readyz", include_in_schema=False)
    async def readiness(response: Response) -> dict[str, object]:
        failures: dict[str, str] = {}
        for index, check in enumerate(checks):
            name = getattr(check, "__name__", f"check_{index}")
            try:
                await asyncio.wait_for(check(), timeout=timeout_seconds)
            except Exception as exc:
                failures[name] = f"{type(exc).__name__}: {exc}"
        if failures:
            response.status_code = HTTPStatus.SERVICE_UNAVAILABLE
            return {"status": "unavailable", "checks": failures}
        return {"status": "ok", "checks": {}}

    return router
