import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import require_write_api_key
from src.db.session import get_db_session
from src.models.allocation import AllocationStatus
from src.schemas.allocation import AllocationCreate, AllocationRead
from src.services.allocation_service import AllocationService

router = APIRouter(prefix="/allocations", tags=["Allocations"])


def get_allocation_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AllocationService:
    """Dependency factory providing an initialized AllocationService instance."""
    return AllocationService(session)


AllocationServiceDep = Annotated[AllocationService, Depends(get_allocation_service)]


@router.post(
    "",
    dependencies=[Depends(require_write_api_key)],
    response_model=AllocationRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Allocate a relief resource to an assistance request",
    description=(
        "Atomically reserves available resource quantity for an open request "
        "under coordinator authorization."
    ),
)
async def create_allocation(
    payload: AllocationCreate,
    service: AllocationServiceDep,
) -> AllocationRead:
    """Create a new resource allocation enforcing inventory and lifecycle invariants."""
    allocation = await service.create_allocation(payload)
    return AllocationRead.model_validate(allocation)


@router.get(
    "/{allocation_id}",
    response_model=AllocationRead,
    status_code=http_status.HTTP_200_OK,
    summary="Get allocation details by identifier",
    description="Fetches a resource allocation record by UUID. Returns 404 if not found.",
)
async def get_allocation_by_id(
    allocation_id: uuid.UUID,
    service: AllocationServiceDep,
) -> AllocationRead:
    """Retrieve a resource allocation by its universal identifier."""
    allocation = await service.get_by_id(allocation_id)
    if allocation is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Allocation with identifier '{allocation_id}' was not found.",
        )
    return AllocationRead.model_validate(allocation)


@router.get(
    "",
    response_model=list[AllocationRead],
    status_code=http_status.HTTP_200_OK,
    summary="List resource allocations",
    description="Returns a paginated and optionally filtered list of resource allocations.",
)
async def list_allocations(
    service: AllocationServiceDep,
    request_id: Annotated[
        uuid.UUID | None, Query(description="Filter by target assistance request UUID")
    ] = None,
    resource_id: Annotated[
        uuid.UUID | None, Query(description="Filter by allocated resource UUID")
    ] = None,
    status: Annotated[
        AllocationStatus | None, Query(description="Filter by allocation lifecycle status")
    ] = None,
    offset: Annotated[int, Query(ge=0, description="Number of initial records to skip")] = 0,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Maximum number of records to return")
    ] = 50,
) -> Sequence[AllocationRead]:
    """List resource allocations with optional entity/status filters and pagination."""
    allocations = await service.list_allocations(
        request_id=request_id,
        resource_id=resource_id,
        allocation_status=status,
        offset=offset,
        limit=limit,
    )
    return [AllocationRead.model_validate(a) for a in allocations]
