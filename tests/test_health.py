from fastapi import status
from fastapi.testclient import TestClient

from src.main import app

client = TestClient(app)


def test_health_check_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "Share Help API"}


def test_health_check_returns_request_id_header() -> None:
    """Verify health endpoint attaches a generated X-Request-ID response header."""
    response = client.get("/health")
    assert response.status_code == status.HTTP_200_OK
    assert "X-Request-ID" in response.headers
    assert len(response.headers["X-Request-ID"]) > 0


def test_health_check_preserves_incoming_request_id() -> None:
    """Verify middleware echoes a caller-supplied X-Request-ID header."""
    correlation_id = "req-gulf-coast-test-001"
    response = client.get("/health", headers={"X-Request-ID": correlation_id})
    assert response.status_code == status.HTTP_200_OK
    assert response.headers["X-Request-ID"] == correlation_id
