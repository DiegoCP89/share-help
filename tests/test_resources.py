import uuid
from collections.abc import Generator, Sequence
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from src.api.v1.resources import get_resource_service
from src.main import app
from src.models.resource import Resource, ResourceCategory, ResourceStatus
from src.schemas.resource import ResourceCreate
from src.services.resource_service import ResourceService


class FakeResourceService(ResourceService):
    """In-memory fake implementation of ResourceService for deterministic HTTP tests."""

    def __init__(self, active_donor_ids: set[uuid.UUID]) -> None:
        self.active_donor_ids = active_donor_ids
        self.resources: dict[uuid.UUID, Resource] = {}

    async def get_by_id(self, resource_id: uuid.UUID) -> Resource | None:
        return self.resources.get(resource_id)

    async def list_resources(
        self,
        category: ResourceCategory | None = None,
        resource_status: ResourceStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Resource]:
        items = list(self.resources.values())

        if category is not None:
            items = [r for r in items if r.category == category]

        if resource_status is not None:
            items = [r for r in items if r.status == resource_status]

        return items[offset : offset + limit]

    async def create_resource(self, payload: ResourceCreate) -> Resource:
        if payload.donor_id not in self.active_donor_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Active donor with identifier '{payload.donor_id}' was not found.",
            )

        now = datetime.now(UTC)
        new_resource = Resource(
            id=uuid.uuid4(),
            donor_id=payload.donor_id,
            category=payload.category,
            item_name=payload.item_name,
            total_quantity=payload.total_quantity,
            available_quantity=payload.total_quantity,
            unit_of_measure=payload.unit_of_measure,
            status=ResourceStatus.AVAILABLE,
            latitude=payload.latitude,
            longitude=payload.longitude,
            location_description=payload.location_description,
            created_at=now,
            updated_at=now,
        )
        self.resources[new_resource.id] = new_resource
        return new_resource


@pytest.fixture
def valid_donor_id() -> uuid.UUID:
    """Provides a deterministic UUID representing a registered active donor."""
    return uuid.uuid4()


@pytest.fixture
def fake_service(valid_donor_id: uuid.UUID) -> FakeResourceService:
    """Provides an isolated in-memory ResourceService preloaded with one valid donor."""
    return FakeResourceService(active_donor_ids={valid_donor_id})


@pytest.fixture
def client(fake_service: FakeResourceService) -> Generator[TestClient]:
    """Test client fixture overriding ResourceService dependency with clean teardown."""
    app.dependency_overrides[get_resource_service] = lambda: fake_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_create_resource_success(client: TestClient, valid_donor_id: uuid.UUID) -> None:
    """Verify successful resource creation initializes available_quantity and AVAILABLE status."""
    payload = {
        "donor_id": str(valid_donor_id),
        "category": "CONSUMABLE",
        "item_name": "Bottled Drinking Water (1L)",
        "total_quantity": "500.00",
        "unit_of_measure": "liters",
        "latitude": "29.760427",
        "longitude": "-95.369803",
        "location_description": "Houston Staging Warehouse B",
    }
    response = client.post("/api/v1/resources", json=payload)
    assert response.status_code == status.HTTP_201_CREATED

    data = response.json()
    assert data["item_name"] == payload["item_name"]
    assert data["category"] == "CONSUMABLE"
    assert data["status"] == "AVAILABLE"
    assert Decimal(str(data["total_quantity"])) == Decimal("500.00")
    assert Decimal(str(data["available_quantity"])) == Decimal("500.00")
    assert "id" in data


def test_create_resource_unknown_donor_returns_404(client: TestClient) -> None:
    """Verify registering a resource for a non-existent donor is rejected with HTTP 404."""
    payload = {
        "donor_id": str(uuid.uuid4()),
        "category": "ASSET",
        "item_name": "Portable Diesel Generator",
        "total_quantity": "2.00",
        "unit_of_measure": "units",
    }
    response = client.post("/api/v1/resources", json=payload)
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_create_resource_invalid_quantity_returns_422(
    client: TestClient, valid_donor_id: uuid.UUID
) -> None:
    """Verify zero or negative quantities fail Pydantic boundary validation with HTTP 422."""
    payload = {
        "donor_id": str(valid_donor_id),
        "category": "CONSUMABLE",
        "item_name": "First Aid Kits",
        "total_quantity": "0.00",
        "unit_of_measure": "boxes",
    }
    response = client.post("/api/v1/resources", json=payload)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_create_resource_invalid_latitude_returns_422(
    client: TestClient, valid_donor_id: uuid.UUID
) -> None:
    """Verify out-of-bounds geographic coordinates fail validation with HTTP 422."""
    payload = {
        "donor_id": str(valid_donor_id),
        "category": "ASSET",
        "item_name": "Inflatable Rescue Boat",
        "total_quantity": "1.00",
        "unit_of_measure": "units",
        "latitude": "95.500000",
    }
    response = client.post("/api/v1/resources", json=payload)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_get_resource_by_id_success_and_not_found(
    client: TestClient, valid_donor_id: uuid.UUID
) -> None:
    """Verify fetching an existing resource returns 200 and an unknown UUID returns 404."""
    create_res = client.post(
        "/api/v1/resources",
        json={
            "donor_id": str(valid_donor_id),
            "category": "VOLUNTEER_LABOR",
            "item_name": "Emergency Paramedic Shift",
            "total_quantity": "24.00",
            "unit_of_measure": "hours",
        },
    )
    resource_id = create_res.json()["id"]

    found_res = client.get(f"/api/v1/resources/{resource_id}")
    assert found_res.status_code == status.HTTP_200_OK
    assert found_res.json()["id"] == resource_id

    missing_res = client.get(f"/api/v1/resources/{uuid.uuid4()}")
    assert missing_res.status_code == status.HTTP_404_NOT_FOUND


def test_list_resources_filter_by_category(client: TestClient, valid_donor_id: uuid.UUID) -> None:
    """Verify listing resources honors category query filter."""
    client.post(
        "/api/v1/resources",
        json={
            "donor_id": str(valid_donor_id),
            "category": "CONSUMABLE",
            "item_name": "Canned Beans",
            "total_quantity": "100.00",
            "unit_of_measure": "cans",
        },
    )
    client.post(
        "/api/v1/resources",
        json={
            "donor_id": str(valid_donor_id),
            "category": "FINANCIAL",
            "item_name": "Emergency Relief Fund",
            "total_quantity": "5000.00",
            "unit_of_measure": "USD",
        },
    )

    response = client.get("/api/v1/resources?category=FINANCIAL")
    assert response.status_code == status.HTTP_200_OK
    data = response.json()
    assert len(data) == 1
    assert data[0]["category"] == "FINANCIAL"
    assert data[0]["item_name"] == "Emergency Relief Fund"
