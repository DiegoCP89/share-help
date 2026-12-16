import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi import status as http_status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import require_write_api_key
from src.db.session import get_db_session
from src.models.request import AssistanceCategory, RequestStatus, UrgencyLevel
from src.schemas.request import AssistanceRequestCreate, AssistanceRequestRead
from src.services.request_service import AssistanceRequestService

router = APIRouter(prefix="/requests", tags=["Assistance Requests"])


def get_request_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> AssistanceRequestService:
    """Dependency factory providing an initialized AssistanceRequestService instance."""
    return AssistanceRequestService(session)


RequestServiceDep = Annotated[AssistanceRequestService, Depends(get_request_service)]


@router.post(
    "",
    dependencies=[Depends(require_write_api_key)],
    response_model=AssistanceRequestRead,
    status_code=http_status.HTTP_201_CREATED,
    summary="Submit a new emergency assistance request",
    description=(
        "Registers a field aid request, validating active requester and setting status to PENDING."
    ),
)
async def create_assistance_request(
    payload: AssistanceRequestCreate,
    service: RequestServiceDep,
) -> AssistanceRequestRead:
    """Create a new assistance request enforcing requester existence and initial status."""
    request_obj = await service.create_request(payload)
    return AssistanceRequestRead.model_validate(request_obj)


@router.get(
    "/{request_id}",
    response_model=AssistanceRequestRead,
    status_code=http_status.HTTP_200_OK,
    summary="Get assistance request details by identifier",
    description="Fetches an assistance request entity by UUID. Returns 404 if not found.",
)
async def get_assistance_request_by_id(
    request_id: uuid.UUID,
    service: RequestServiceDep,
) -> AssistanceRequestRead:
    """Retrieve an emergency assistance request by its universal identifier."""
    request_obj = await service.get_by_id(request_id)
    if request_obj is None:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"Assistance request with identifier '{request_id}' was not found.",
        )
    return AssistanceRequestRead.model_validate(request_obj)


@router.get(
    "",
    response_model=list[AssistanceRequestRead],
    status_code=http_status.HTTP_200_OK,
    summary="List emergency assistance requests",
    description="Returns a paginated and optionally filtered list of assistance requests.",
)
async def list_assistance_requests(
    service: RequestServiceDep,
    category: Annotated[
        AssistanceCategory | None, Query(description="Filter by assistance category")
    ] = None,
    urgency: Annotated[
        UrgencyLevel | None, Query(description="Filter by triage urgency level")
    ] = None,
    status: Annotated[
        RequestStatus | None, Query(description="Filter by request lifecycle status")
    ] = None,
    offset: Annotated[int, Query(ge=0, description="Number of initial records to skip")] = 0,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Maximum number of records to return")
    ] = 50,
) -> Sequence[AssistanceRequestRead]:
    """List assistance requests with optional category, urgency, status filters and pagination."""
    requests = await service.list_requests(
        category=category,
        urgency=urgency,
        request_status=status,
        offset=offset,
        limit=limit,
    )
    return [AssistanceRequestRead.model_validate(r) for r in requests]
