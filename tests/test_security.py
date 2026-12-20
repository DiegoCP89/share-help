import pytest
from fastapi import status
from fastapi.testclient import TestClient

from src.core.config import settings
from src.main import app

client = TestClient(app)


def test_post_users_missing_api_key_returns_401(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify write endpoint returns 401 when API_KEY is set and X-API-Key is missing."""
    monkeypatch.setattr(settings, "API_KEY", "test-secret-key")

    response = client.post(
        "/api/v1/users",
        json={
            "full_name": "Test Coordinator",
            "email": "coord.missing.key@example.org",
            "role": "COORDINATOR",
        },
    )

    assert response.status_code == status.HTTP_401_UNAUTHORIZED
    assert response.headers.get("WWW-Authenticate") == "ApiKey"


def test_post_users_invalid_api_key_returns_403(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify write endpoint returns 403 when X-API-Key does not match configured key."""
    monkeypatch.setattr(settings, "API_KEY", "test-secret-key")

    response = client.post(
        "/api/v1/users",
        headers={"X-API-Key": "wrong-key"},
        json={
            "full_name": "Test Coordinator",
            "email": "coord.wrong.key@example.org",
            "role": "COORDINATOR",
        },
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_get_health_remains_accessible_when_api_key_is_set(monkeypatch: pytest.MonkeyPatch) -> None:
    """Verify read/health endpoint still works without X-API-Key when API_KEY is set."""
    monkeypatch.setattr(settings, "API_KEY", "test-secret-key")

    response = client.get("/health")

    assert response.status_code == status.HTTP_200_OK
    assert response.json()["status"] == "healthy"
