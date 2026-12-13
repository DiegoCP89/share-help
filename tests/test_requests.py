import uuid
from collections.abc import Generator, Sequence
from datetime import UTC, datetime

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from src.api.v1.requests import get_request_service
from src.main import app
from src.models.request import (
    AssistanceCategory,
    AssistanceRequest,
    RequestStatus,
    UrgencyLevel,
)
from src.schemas.request import AssistanceRequestCreate
from src.services.request_service import AssistanceRequestService


class FakeAssistanceRequestService(AssistanceRequestService):
    """In-memory fake implementation of AssistanceRequestService for HTTP tests."""

    def __init__(self, active_requester_ids: set[uuid.UUID]) -> None:
        self.active_requester_ids = active_requester_ids
        self.requests: dict[uuid.UUID, AssistanceRequest] = {}

    async def get_by_id(self, request_id: uuid.UUID) -> AssistanceRequest | None:
        return self.requests.get(request_id)

    async def list_requests(
        self,
        category: AssistanceCategory | None = None,
        urgency: UrgencyLevel | None = None,
        request_status: RequestStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[AssistanceRequest]:
        items = list(self.requests.values())

        if category is not None:
            items = [r for r in items if r.category == category]

        if urgency is not None:
            items = [r for r in items if r.urgency == urgency]

        if request_status is not None:
            items = [r for r in items if r.status == request_status]

        return items[offset : offset + limit]

    async def create_request(self, payload: AssistanceRequestCreate) -> AssistanceRequest:
        if payload.requester_id not in self.active_requester_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Active requester with identifier '{payload.requester_id}' was not found.",
            )

        now = datetime.now(UTC)
        new_request = AssistanceRequest(
            id=uuid.uuid4(),
            requester_id=payload.requester_id,
            category=payload.category,
            urgency=payload.urgency,
            status=RequestStatus.PENDING,
            title=payload.title,
            description=payload.description,
            latitude=payload.latitude,
            longitude=payload.longitude,
            location_description=payload.location_description,
            created_at=now,
            updated_at=now,
        )
        self.requests[new_request.id] = new_request
        return new_request


@pytest.fixture
def valid_requester_id() -> uuid.UUID:
    """Provides a deterministic UUID representing a registered active requester."""
    return uuid.uuid4()


@pytest.fixture
def fake_service(valid_requester_id: uuid.UUID) -> FakeAssistanceRequestService:
    """Provides an isolated in-memory service preloaded with one active requester."""
    return FakeAssistanceRequestService(active_requester_ids={valid_requester_id})


@pytest.fixture
def client(fake_service: FakeAssistanceRequestService) -> Generator[TestClient]:
    """Test client fixture overriding request service dependency with clean teardown."""
    app.dependency_overrides[get_request_service] = lambda: fake_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_create_request_defaults_to_medium_urgency_and_pending_status(
    client: TestClient, valid_requester_id: uuid.UUID
) -> None:
    """Verify omitted urgency defaults to MEDIUM and initial status is forced to PENDING."""
    payload = {
        "requester_id": str(valid_requester_id),
        "category": "FOOD_WATER",
        "title": "Drinking water needed for 4 people",
        "description": "Family stranded without tap water after coastal flooding.",
        "latitude": "29.951065",
        "longitude": "-90.071533",
        "location_description": "Lower Ninth Ward, New Orleans",
    }
    response = client.post("/api/v1/requests", json=payload)
    assert response.status_code == status.HTTP_201_CREATED

    data = response.json()
    assert data["title"] == payload["title"]
    assert data["category"] == "FOOD_WATER"
    assert data["urgency"] == "MEDIUM"
    assert data["status"] == "PENDING"
    assert "id" in data


def test_create_request_unknown_requester_returns_404(client: TestClient) -> None:
    """Verify submitting a request for an unknown or inactive user returns HTTP 404."""
    payload = {
        "requester_id": str(uuid.uuid4()),
        "category": "MEDICAL",
        "urgency": "CRITICAL",
        "title": "Insulin refrigeration emergency",
        "description": "Power outage threatening insulin supply for elderly patient.",
    }
    response = client.post("/api/v1/requests", json=payload)
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_create_request_short_title_returns_422(
    client: TestClient, valid_requester_id: uuid.UUID
) -> None:
    """Verify title shorter than 3 characters fails schema validation with HTTP 422."""
    payload = {
        "requester_id": str(valid_requester_id),
        "category": "SHELTER",
        "title": "Hi",
        "description": "Need temporary dry shelter for tonight.",
    }
    response = client.post("/api/v1/requests", json=payload)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_get_request_by_id_success_and_not_found(
    client: TestClient, valid_requester_id: uuid.UUID
) -> None:
    """Verify fetching an existing request returns 200 and an unknown UUID returns 404."""
    create_res = client.post(
        "/api/v1/requests",
        json={
            "requester_id": str(valid_requester_id),
            "category": "LOGISTICS",
            "title": "Debris clearing chainsaw crew",
            "description": "Fallen oak tree blocking main neighborhood access road.",
        },
    )
    request_id = create_res.json()["id"]

    found_res = client.get(f"/api/v1/requests/{request_id}")
    assert found_res.status_code == status.HTTP_200_OK
    assert found_res.json()["id"] == request_id

    missing_res = client.get(f"/api/v1/requests/{uuid.uuid4()}")
    assert missing_res.status_code == status.HTTP_404_NOT_FOUND


def test_list_requests_filters_and_pagination_guard(
    client: TestClient, valid_requester_id: uuid.UUID
) -> None:
    """Verify query filtering by urgency/category and HTTP 422 rejection when limit > 100."""
    client.post(
        "/api/v1/requests",
        json={
            "requester_id": str(valid_requester_id),
            "category": "EVACUATION",
            "urgency": "CRITICAL",
            "title": "Rooftop boat rescue required",
            "description": "Rising floodwaters inside single-story home, two adults.",
        },
    )
    client.post(
        "/api/v1/requests",
        json={
            "requester_id": str(valid_requester_id),
            "category": "FOOD_WATER",
            "urgency": "LOW",
            "title": "Non-perishable canned food box",
            "description": "Supply replenishment for next week.",
        },
    )

    filtered_res = client.get("/api/v1/requests?category=EVACUATION&urgency=CRITICAL")
    assert filtered_res.status_code == status.HTTP_200_OK
    data = filtered_res.json()
    assert len(data) == 1
    assert data[0]["category"] == "EVACUATION"
    assert data[0]["urgency"] == "CRITICAL"

    overflow_res = client.get("/api/v1/requests?limit=500")
    assert overflow_res.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
