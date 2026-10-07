from collections.abc import AsyncIterator

import pytest
from catalog_service.main import app
from httpx import ASGITransport, AsyncClient


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://catalog.test") as http_client:
        yield http_client


async def test_liveness(client: AsyncClient) -> None:
    response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_openapi_is_exposed(client: AsyncClient) -> None:
    response = await client.get("/api/catalog/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "catalog"


async def test_security_headers_are_present(client: AsyncClient) -> None:
    response = await client.get("/healthz")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Content-Security-Policy"].startswith("default-src 'none'")
