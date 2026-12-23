from httpx import AsyncClient


async def test_liveness(client: AsyncClient) -> None:
    response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_readiness(client: AsyncClient) -> None:
    response = await client.get("/readyz")

    assert response.status_code == 200


async def test_openapi_is_exposed(client: AsyncClient) -> None:
    response = await client.get("/api/notifications/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "notification"


async def test_security_headers_are_present(client: AsyncClient) -> None:
    response = await client.get("/healthz")

    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Content-Security-Policy"].startswith("default-src 'none'")
