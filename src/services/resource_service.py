import uuid
from collections.abc import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.resource import Resource, ResourceCategory, ResourceStatus
from src.models.user import User
from src.schemas.resource import ResourceCreate


class ResourceService:
    """Domain service encapsulating business rules and persistence for relief resources."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, resource_id: uuid.UUID) -> Resource | None:
        """Retrieve a relief resource entity by its unique identifier."""
        statement = select(Resource).where(Resource.id == resource_id)
        result = await self.session.execute(statement)
        return result.scalars().first()

    async def list_resources(
        self,
        category: ResourceCategory | None = None,
        resource_status: ResourceStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[Resource]:
        """Retrieve a paginated and optionally filtered collection of resources."""
        statement = select(Resource)

        if category is not None:
            statement = statement.where(Resource.category == category)

        if resource_status is not None:
            statement = statement.where(Resource.status == resource_status)

        statement = statement.offset(offset).limit(limit).order_by(Resource.created_at.desc())
        result = await self.session.execute(statement)
        return result.scalars().all()

    async def create_resource(self, payload: ResourceCreate) -> Resource:
        """Register a new relief resource enforcing donor existence and inventory invariants."""
        donor_stmt = select(User).where(User.id == payload.donor_id, User.is_active.is_(True))
        donor_result = await self.session.execute(donor_stmt)
        donor = donor_result.scalars().first()

        if donor is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Active donor with identifier '{payload.donor_id}' was not found.",
            )

        new_resource = Resource(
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
        )

        self.session.add(new_resource)
        await self.session.commit()
        await self.session.refresh(new_resource)
        return new_resource
