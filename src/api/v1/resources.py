import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import require_write_api_key
from src.db.session import get_db_session
from src.models.resource import ResourceCategory, ResourceStatus
from src.schemas.resource import ResourceCreate, ResourceRead
from src.services.resource_service import ResourceService

router = APIRouter(prefix="/resources", tags=["Resources"])


def get_resource_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> ResourceService:
    """Dependency factory providing an initialized ResourceService instance."""
    return ResourceService(session)


ResourceServiceDep = Annotated[ResourceService, Depends(get_resource_service)]


@router.post(
    "",
    dependencies=[Depends(require_write_api_key)],
    response_model=ResourceRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Register a new disaster relief resource",
    description="Registers a donated supply or asset, initializing available quantity.",
)
async def create_resource(
    payload: ResourceCreate,
    service: ResourceServiceDep,
) -> ResourceRead:
    """Create a new relief resource enforcing donor existence and inventory invariants."""
    resource = await service.create_resource(payload)
    return ResourceRead.model_validate(resource)


@router.get(
    "/{resource_id}",
    response_model=ResourceRead,
    status_code=http_status.HTTP_200_OK,
    summary="Get resource details by identifier",
    description="Fetches a relief resource entity by UUID. Returns 404 if not found.",
)
async def get_resource_by_id(
    resource_id: uuid.UUID,
    service: ResourceServiceDep,
) -> ResourceRead:
    """Retrieve a relief resource by its universal identifier."""
    resource = await service.get_by_id(resource_id)
    if resource is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Resource with identifier '{resource_id}' was not found.",
        )
    return ResourceRead.model_validate(resource)


@router.get(
    "",
    response_model=list[ResourceRead],
    status_code=http_status.HTTP_200_OK,
    summary="List relief resources",
    description="Returns a paginated and optionally filtered list of relief resources.",
)
async def list_resources(
    service: ResourceServiceDep,
    category: Annotated[
        ResourceCategory | None, Query(description="Filter by resource category")
    ] = None,
    status: Annotated[
        ResourceStatus | None, Query(description="Filter by resource lifecycle status")
    ] = None,
    offset: Annotated[int, Query(ge=0, description="Number of initial records to skip")] = 0,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Maximum number of records to return")
    ] = 50,
) -> Sequence[ResourceRead]:
    """List relief resources with optional category/status filters and pagination."""
    resources = await service.list_resources(
        category=category,
        resource_status=status,
        offset=offset,
        limit=limit,
    )
    return [ResourceRead.model_validate(r) for r in resources]
