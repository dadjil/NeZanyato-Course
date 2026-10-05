from collections.abc import AsyncIterator, Sequence
from typing import Any

import pytest
from fastapi import APIRouter
from httpx import ASGITransport, AsyncClient
from nezanyato_common.config import BaseServiceSettings, Environment
from nezanyato_common.web.app import create_app
from nezanyato_common.web.errors import ConflictError
from nezanyato_common.web.health import HealthCheck
from pydantic import BaseModel


class ItemQuery(BaseModel):
    limit: int


def build_test_app(checks: Sequence[HealthCheck] = ()) -> Any:
    settings = BaseServiceSettings(
        service_name="test-service",
        service_version="0.0.0",
        environment=Environment.TEST,
        api_prefix="/api/test",
    )
    router = APIRouter()

    @router.get("/conflict")
    async def conflict() -> None:
        raise ConflictError("slot already taken")

    @router.get("/unexpected")
    async def unexpected() -> None:
        raise RuntimeError("database password is hunter2")

    @router.get("/items")
    async def items(query: ItemQuery) -> dict[str, int]:
        return {"limit": query.limit}

    return create_app(settings=settings, routers=[router], readiness_checks=checks)


def build_client(app: Any, *, raise_app_exceptions: bool = True) -> AsyncClient:
    return AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=raise_app_exceptions),
        base_url="http://test",
    )


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with build_client(build_test_app()) as http_client:
        yield http_client


async def test_app_error_is_rendered_as_problem_details(client: AsyncClient) -> None:
    response = await client.get("/api/test/conflict")

    assert response.status_code == 409
    assert response.headers["content-type"] == "application/problem+json"
    body = response.json()
    assert body["code"] == "conflict"
    assert body["title"] == "Conflict"
    assert body["detail"] == "slot already taken"
    assert body["instance"] == "/api/test/conflict"


async def test_validation_error_is_rendered_as_problem_details(client: AsyncClient) -> None:
    response = await client.get("/api/test/items")

    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_error"
    assert body["errors"]


async def test_unhandled_error_does_not_leak_details() -> None:
    async with build_client(build_test_app(), raise_app_exceptions=False) as http_client:
        response = await http_client.get("/api/test/unexpected")

    assert response.status_code == 500
    body = response.json()
    assert body["detail"] == "An unexpected error occurred"
    assert "hunter2" not in response.text


async def test_request_id_is_propagated(client: AsyncClient) -> None:
    response = await client.get("/healthz", headers={"X-Request-ID": "request-123"})

    assert response.headers["X-Request-ID"] == "request-123"
    assert "X-Response-Time-Ms" in response.headers


async def test_request_id_is_generated(client: AsyncClient) -> None:
    response = await client.get("/healthz")

    assert len(response.headers["X-Request-ID"]) == 32


async def test_unknown_route_returns_problem_details(client: AsyncClient) -> None:
    response = await client.get("/api/test/missing")

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "not_found"


async def test_readiness_reports_failures() -> None:
    async def database_check() -> None:
        raise RuntimeError("connection refused")

    async with build_client(build_test_app([database_check])) as http_client:
        response = await http_client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["status"] == "unavailable"
    assert "database_check" in response.json()["checks"]


async def test_readiness_reports_success() -> None:
    async def database_check() -> None:
        return None

    async with build_client(build_test_app([database_check])) as http_client:
        response = await http_client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "checks": {}}


async def test_docs_have_relaxed_content_security_policy(client: AsyncClient) -> None:
    response = await client.get("/api/test/docs")

    assert response.status_code == 200
    assert "cdn.jsdelivr.net" in response.headers["Content-Security-Policy"]
