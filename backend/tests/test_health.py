"""HTTP checks for liveness, UTF-8 JSON, CORS, and error bodies."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_ok_and_utf8_arabic() -> None:
    """Health returns OK and the Arabic name as raw UTF-8, not slash-u escapes."""
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "Al-Kafeel Bot",
        "service_ar": "بوت الكفيل",
    }
    assert "utf-8" in response.headers["content-type"].lower()
    assert "بوت الكفيل".encode("utf-8") in response.content
    assert b"\\u0628" not in response.content


def test_cors_allows_configured_origin() -> None:
    """The Vite dev origin receives an allow-origin header."""
    response = client.get("/api/health", headers={"Origin": "http://localhost:5173"})

    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_unknown_route_is_json() -> None:
    """Missing routes use the JSON error handler."""
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.json()["detail"] == "Not Found"
