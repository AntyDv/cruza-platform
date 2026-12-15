from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_liveness():
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


def test_platform_health_is_cors_accessible_from_neighbor():
    response = client.get(
        "/api/v1/platform/health",
        headers={"Origin": "http://localhost:5173"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["service"] == "CRUZA API"
    assert payload["status"] == "ok"
    assert isinstance(payload["timestamp_utc"], str)
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_neighbor_cors_preflight_allows_health_request():
    response = client.options(
        "/api/v1/platform/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "GET" in response.headers["access-control-allow-methods"]
