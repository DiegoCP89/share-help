import uuid
from collections.abc import Sequence
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.allocation import Allocation, AllocationStatus
from src.models.request import AssistanceRequest, RequestStatus
from src.models.resource import Resource, ResourceStatus
from src.models.user import User
from src.schemas.allocation import AllocationCreate


class AllocationService:
    """Domain service managing transactional resource allocations to requests."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, allocation_id: uuid.UUID) -> Allocation | None:
        """Retrieve a resource allocation record by its unique identifier."""
        statement = select(Allocation).where(Allocation.id == allocation_id)
        result = await self.session.execute(statement)
        return result.scalars().first()

    async def list_allocations(
        self,
        request_id: uuid.UUID | None = None,
        resource_id: uuid.UUID | None = None,
        allocation_status: AllocationStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Allocation]:
        """Retrieve a paginated and optionally filtered collection of allocations."""
        statement = select(Allocation)

        if request_id is not None:
            statement = statement.where(Allocation.request_id == request_id)

        if resource_id is not None:
            statement = statement.where(Allocation.resource_id == resource_id)

        if allocation_status is not None:
            statement = statement.where(Allocation.status == allocation_status)

        statement = statement.offset(offset).limit(limit).order_by(Allocation.created_at.desc())
        result = await self.session.execute(statement)
        return result.scalars().all()

    async def create_allocation(self, payload: AllocationCreate) -> Allocation:
        """Atomically allocate available resource quantity to an open assistance request."""
        # 1. Validate active coordinator
        coord_stmt = select(User).where(
            User.id == payload.coordinator_id,
            User.is_active.is_(True),
        )
        coord_result = await self.session.execute(coord_stmt)
        if coord_result.scalars().first() is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=(
                    f"Active coordinator with identifier '{payload.coordinator_id}' was not found."
                ),
            )

        # 2. Lock and validate target assistance request
        req_stmt = (
            select(AssistanceRequest)
            .where(AssistanceRequest.id == payload.request_id)
            .with_for_update()
        )
        req_result = await self.session.execute(req_stmt)
        request_obj = req_result.scalars().first()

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

        # 3. Lock and validate target resource inventory
        res_stmt = select(Resource).where(Resource.id == payload.resource_id).with_for_update()
        res_result = await self.session.execute(res_stmt)
        resource = res_result.scalars().first()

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
                detail=(
                    f"Insufficient available quantity. Requested: {payload.allocated_quantity}, "
                    f"available: {resource.available_quantity}."
                ),
            )

        # 4. Mutate inventory, update request lifecycle, and persist allocation atomically
        resource.available_quantity -= payload.allocated_quantity
        if resource.available_quantity == Decimal("0"):
            resource.status = ResourceStatus.ALLOCATED

        if request_obj.status in {RequestStatus.PENDING, RequestStatus.TRIAGED}:
            request_obj.status = RequestStatus.MATCHED

        new_allocation = Allocation(
            request_id=payload.request_id,
            resource_id=payload.resource_id,
            coordinator_id=payload.coordinator_id,
            allocated_quantity=payload.allocated_quantity,
            status=AllocationStatus.COMMITTED,
            notes=payload.notes,
        )

        self.session.add(new_allocation)
        await self.session.commit()
        await self.session.refresh(new_allocation)
        return new_allocation
