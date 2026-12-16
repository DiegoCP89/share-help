import uuid
from collections.abc import Generator, Sequence
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient

from src.api.v1.allocations import get_allocation_service
from src.main import app
from src.models.allocation import Allocation, AllocationStatus
from src.models.request import AssistanceCategory, AssistanceRequest, RequestStatus, UrgencyLevel
from src.models.resource import Resource, ResourceCategory, ResourceStatus
from src.schemas.allocation import AllocationCreate
from src.services.allocation_service import AllocationService


class FakeAllocationService(AllocationService):
    """In-memory fake implementation of AllocationService simulating atomic state updates."""

    def __init__(
        self,
        active_coordinator_ids: set[uuid.UUID],
        requests: dict[uuid.UUID, AssistanceRequest],
        resources: dict[uuid.UUID, Resource],
    ) -> None:
        self.active_coordinator_ids = active_coordinator_ids
        self.requests = requests
        self.resources = resources
        self.allocations: dict[uuid.UUID, Allocation] = {}

    async def get_by_id(self, allocation_id: uuid.UUID) -> Allocation | None:
        return self.allocations.get(allocation_id)

    async def list_allocations(
        self,
        request_id: uuid.UUID | None = None,
        resource_id: uuid.UUID | None = None,
        allocation_status: AllocationStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Allocation]:
        items = list(self.allocations.values())

        if request_id is not None:
            items = [a for a in items if a.request_id == request_id]

        if resource_id is not None:
            items = [a for a in items if a.resource_id == resource_id]

        if allocation_status is not None:
            items = [a for a in items if a.status == allocation_status]

        return items[offset : offset + limit]

    async def create_allocation(self, payload: AllocationCreate) -> Allocation:
        if payload.coordinator_id not in self.active_coordinator_ids:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    f"Active coordinator with identifier '{payload.coordinator_id}' was not found."
                ),
            )

        request_obj = self.requests.get(payload.request_id)
        if request_obj is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Assistance request with identifier '{payload.request_id}' was not found.",
            )

        if request_obj.status in {RequestStatus.FULFILLED, RequestStatus.CANCELLED}:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(f"Cannot allocate resources to request in '{request_obj.status}' status."),
            )

        resource = self.resources.get(payload.resource_id)
        if resource is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Resource with identifier '{payload.resource_id}' was not found.",
            )

        if resource.status != ResourceStatus.AVAILABLE:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Resource is not available for allocation (status: '{resource.status}').",
            )

        if resource.available_quantity < payload.allocated_quantity:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Insufficient available quantity.",
            )

        resource.available_quantity -= payload.allocated_quantity
        if resource.available_quantity == Decimal("0"):
            resource.status = ResourceStatus.ALLOCATED

        if request_obj.status in {RequestStatus.PENDING, RequestStatus.TRIAGED}:
            request_obj.status = RequestStatus.MATCHED

        now = datetime.now(UTC)
        new_allocation = Allocation(
            id=uuid.uuid4(),
            request_id=payload.request_id,
            resource_id=payload.resource_id,
            coordinator_id=payload.coordinator_id,
            allocated_quantity=payload.allocated_quantity,
            status=AllocationStatus.COMMITTED,
            notes=payload.notes,
            created_at=now,
            updated_at=now,
        )
        self.allocations[new_allocation.id] = new_allocation
        return new_allocation


@pytest.fixture
def coordinator_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def open_request() -> AssistanceRequest:
    now = datetime.now(UTC)
    return AssistanceRequest(
        id=uuid.uuid4(),
        requester_id=uuid.uuid4(),
        category=AssistanceCategory.FOOD_WATER,
        urgency=UrgencyLevel.HIGH,
        status=RequestStatus.PENDING,
        title="Emergency water supply",
        description="Family of five isolated without clean water.",
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def available_resource() -> Resource:
    now = datetime.now(UTC)
    return Resource(
        id=uuid.uuid4(),
        donor_id=uuid.uuid4(),
        category=ResourceCategory.CONSUMABLE,
        item_name="Drinking Water Cases",
        total_quantity=Decimal("100.00"),
        available_quantity=Decimal("100.00"),
        unit_of_measure="cases",
        status=ResourceStatus.AVAILABLE,
        created_at=now,
        updated_at=now,
    )


@pytest.fixture
def fake_service(
    coordinator_id: uuid.UUID,
    open_request: AssistanceRequest,
    available_resource: Resource,
) -> FakeAllocationService:
    return FakeAllocationService(
        active_coordinator_ids={coordinator_id},
        requests={open_request.id: open_request},
        resources={available_resource.id: available_resource},
    )


@pytest.fixture
def client(fake_service: FakeAllocationService) -> Generator[TestClient]:
    app.dependency_overrides[get_allocation_service] = lambda: fake_service
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_create_allocation_updates_inventory_and_request_status(
    client: TestClient,
    coordinator_id: uuid.UUID,
    open_request: AssistanceRequest,
    available_resource: Resource,
) -> None:
    """Verify partial allocation deducts stock, commits, and marks request MATCHED."""
    payload = {
        "request_id": str(open_request.id),
        "resource_id": str(available_resource.id),
        "coordinator_id": str(coordinator_id),
        "allocated_quantity": "60.00",
        "notes": "Dispatch via North Sector van.",
    }
    response = client.post("/api/v1/allocations", json=payload)
    assert response.status_code == status.HTTP_201_CREATED

    data = response.json()
    assert data["status"] == "COMMITTED"
    assert Decimal(str(data["allocated_quantity"])) == Decimal("60.00")
    assert available_resource.available_quantity == Decimal("40.00")
    assert available_resource.status == ResourceStatus.AVAILABLE
    assert open_request.status == RequestStatus.MATCHED


def test_create_allocation_exhausting_stock_marks_resource_allocated(
    client: TestClient,
    coordinator_id: uuid.UUID,
    open_request: AssistanceRequest,
    available_resource: Resource,
) -> None:
    """Verify allocating 100% of available stock transitions resource status to ALLOCATED."""
    payload = {
        "request_id": str(open_request.id),
        "resource_id": str(available_resource.id),
        "coordinator_id": str(coordinator_id),
        "allocated_quantity": "100.00",
    }
    response = client.post("/api/v1/allocations", json=payload)
    assert response.status_code == status.HTTP_201_CREATED
    assert available_resource.available_quantity == Decimal("0.00")
    assert available_resource.status == ResourceStatus.ALLOCATED


def test_create_allocation_insufficient_stock_returns_409(
    client: TestClient,
    coordinator_id: uuid.UUID,
    open_request: AssistanceRequest,
    available_resource: Resource,
) -> None:
    """Verify requesting more than available_quantity fails with HTTP 409 Conflict."""
    payload = {
        "request_id": str(open_request.id),
        "resource_id": str(available_resource.id),
        "coordinator_id": str(coordinator_id),
        "allocated_quantity": "150.00",
    }
    response = client.post("/api/v1/allocations", json=payload)
    assert response.status_code == status.HTTP_409_CONFLICT
    assert available_resource.available_quantity == Decimal("100.00")


def test_create_allocation_closed_request_returns_409(
    client: TestClient,
    coordinator_id: uuid.UUID,
    open_request: AssistanceRequest,
    available_resource: Resource,
) -> None:
    """Verify allocating to a FULFILLED or CANCELLED request fails with HTTP 409 Conflict."""
    open_request.status = RequestStatus.FULFILLED
    payload = {
        "request_id": str(open_request.id),
        "resource_id": str(available_resource.id),
        "coordinator_id": str(coordinator_id),
        "allocated_quantity": "10.00",
    }
    response = client.post("/api/v1/allocations", json=payload)
    assert response.status_code == status.HTTP_409_CONFLICT


def test_create_allocation_unknown_coordinator_returns_404(
    client: TestClient,
    open_request: AssistanceRequest,
    available_resource: Resource,
) -> None:
    """Verify unknown coordinator UUID is rejected with HTTP 404 Not Found."""
    payload = {
        "request_id": str(open_request.id),
        "resource_id": str(available_resource.id),
        "coordinator_id": str(uuid.uuid4()),
        "allocated_quantity": "10.00",
    }
    response = client.post("/api/v1/allocations", json=payload)
    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_create_allocation_zero_quantity_returns_422(
    client: TestClient,
    coordinator_id: uuid.UUID,
    open_request: AssistanceRequest,
    available_resource: Resource,
) -> None:
    """Verify zero quantity fails Pydantic schema boundary validation with HTTP 422."""
    payload = {
        "request_id": str(open_request.id),
        "resource_id": str(available_resource.id),
        "coordinator_id": str(coordinator_id),
        "allocated_quantity": "0.00",
    }
    response = client.post("/api/v1/allocations", json=payload)
    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


def test_get_and_list_allocations_by_request(
    client: TestClient,
    coordinator_id: uuid.UUID,
    open_request: AssistanceRequest,
    available_resource: Resource,
) -> None:
    """Verify fetching allocation by ID and filtering list by request_id."""
    create_res = client.post(
        "/api/v1/allocations",
        json={
            "request_id": str(open_request.id),
            "resource_id": str(available_resource.id),
            "coordinator_id": str(coordinator_id),
            "allocated_quantity": "25.00",
        },
    )
    allocation_id = create_res.json()["id"]

    get_res = client.get(f"/api/v1/allocations/{allocation_id}")
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.json()["id"] == allocation_id

    list_res = client.get(f"/api/v1/allocations?request_id={open_request.id}")
    assert list_res.status_code == status.HTTP_200_OK
    items = list_res.json()
    assert len(items) == 1
    assert items[0]["request_id"] == str(open_request.id)
