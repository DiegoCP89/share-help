import uuid
from collections.abc import Generator, Sequence
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from src.api.v1.users import get_user_service
from src.main import app
from src.models.user import User
from src.schemas.user import UserCreate
from src.services.user_service import UserService


class FakeUserService(UserService):
    """In-memory fake implementation of UserService for deterministic HTTP layer tests."""

    def __init__(self) -> None:
        self.users: dict[uuid.UUID, User] = {}

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        user = self.users.get(user_id)
        if user and user.is_active:
            return user
        return None

    async def get_by_email(self, email: str) -> User | None:
        for user in self.users.values():
            if user.email == email:
                return user
        return None

    async def list_active_users(self, offset: int = 0, limit: int = 50) -> Sequence[User]:
        active_users = [u for u in self.users.values() if u.is_active]
        return active_users[offset : offset + limit]

    async def create_user(self, payload: UserCreate) -> User:
        existing = await self.get_by_email(payload.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"User with email '{payload.email}' already exists.",
            )

        now = datetime.now(UTC)
        new_user = User(
            id=uuid.uuid4(),
            email=payload.email,
            full_name=payload.full_name,
            phone_number=payload.phone_number,
            role=payload.role,
            is_active=True,
            created_at=now,
            updated_at=now,
        )
        self.users[new_user.id] = new_user
        return new_user


@pytest.fixture
def fake_service() -> FakeUserService:
    """Provides a fresh, isolated in-memory UserService instance."""
    return FakeUserService()


@pytest.fixture
def client(fake_service: FakeUserService) -> Generator[TestClient]:
    """Test client fixture configuring dependency overrides and ensuring clean teardown."""
    app.dependency_overrides[get_user_service] = lambda: fake_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_create_user_success(client: TestClient) -> None:
    """Verify successful user registration returning HTTP 201 Created and validated schema."""
    payload = {
        "email": "sarah.connor@example.org",
        "full_name": "Sarah Connor",
        "phone_number": "+15125550199",
        "role": "VOLUNTEER",
    }
    response = client.post("/api/v1/users", json=payload)
    assert response.status_code == status.HTTP_201_CREATED

    data = response.json()
    assert data["email"] == payload["email"]
    assert data["full_name"] == payload["full_name"]
    assert data["role"] == "VOLUNTEER"
    assert data["is_active"] is True
    assert "id" in data
    assert "created_at" in data


def test_create_user_duplicate_email_conflict(client: TestClient) -> None:
    """Verify that registering an identical email triggers HTTP 409 Conflict invariant."""
    payload = {
        "email": "duplicate@example.org",
        "full_name": "Original User",
    }
    first_response = client.post("/api/v1/users", json=payload)
    assert first_response.status_code == status.HTTP_201_CREATED

    second_response = client.post("/api/v1/users", json=payload)
    assert second_response.status_code == status.HTTP_409_CONFLICT
    assert "already exists" in second_response.json()["detail"]


def test_create_user_invalid_email_format(client: TestClient) -> None:
    """Verify that malformed email strings are rejected with HTTP 422 Unprocessable Entity."""
    payload = {
        "email": "not-a-valid-email-address",
        "full_name": "Invalid User",
    }
    response = client.post("/api/v1/users", json=payload)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_get_user_by_id_success(client: TestClient) -> None:
    """Verify fetching an existing user by identifier returns HTTP 200 OK."""
    create_res = client.post(
        "/api/v1/users",
        json={"email": "rescue.tech@example.org", "full_name": "Rescue Tech"},
    )
    user_id = create_res.json()["id"]

    get_res = client.get(f"/api/v1/users/{user_id}")
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.json()["id"] == user_id


def test_get_user_by_id_not_found(client: TestClient) -> None:
    """Verify querying an unrecorded UUID returns HTTP 404 Not Found."""
    random_uuid = str(uuid.uuid4())
    response = client.get(f"/api/v1/users/{random_uuid}")
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_list_users_pagination(client: TestClient) -> None:
    """Verify active users collection query honors offset and limit parameters."""
    for i in range(5):
        client.post(
            "/api/v1/users",
            json={"email": f"volunteer{i}@example.org", "full_name": f"Volunteer {i}"},
        )

    response = client.get("/api/v1/users?offset=1&limit=2")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) == 2
