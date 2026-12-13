import uuid
from collections.abc import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.request import (
    AssistanceCategory,
    AssistanceRequest,
    RequestStatus,
    UrgencyLevel,
)
from src.models.user import User
from src.schemas.request import AssistanceRequestCreate


class AssistanceRequestService:
    """Domain service encapsulating business rules and persistence for assistance requests."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, request_id: uuid.UUID) -> AssistanceRequest | None:
        """Retrieve an emergency assistance request by its unique identifier."""
        statement = select(AssistanceRequest).where(AssistanceRequest.id == request_id)
        result = await self.session.execute(statement)
        return result.scalars().first()

    async def list_requests(
        self,
        category: AssistanceCategory | None = None,
        urgency: UrgencyLevel | None = None,
        request_status: RequestStatus | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> Sequence[AssistanceRequest]:
        """Retrieve a paginated and optionally filtered collection of assistance requests."""
        statement = select(AssistanceRequest)

        if category is not None:
            statement = statement.where(AssistanceRequest.category == category)

        if urgency is not None:
            statement = statement.where(AssistanceRequest.urgency == urgency)

        if request_status is not None:
            statement = statement.where(AssistanceRequest.status == request_status)

        statement = (
            statement.offset(offset).limit(limit).order_by(AssistanceRequest.created_at.desc())
        )
        result = await self.session.execute(statement)
        return result.scalars().all()

    async def create_request(self, payload: AssistanceRequestCreate) -> AssistanceRequest:
        """Submit a new assistance request enforcing active requester and initial status."""
        requester_stmt = select(User).where(
            User.id == payload.requester_id,
            User.is_active.is_(True),
        )
        requester_result = await self.session.execute(requester_stmt)
        requester = requester_result.scalars().first()

        if requester is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Active requester with identifier '{payload.requester_id}' was not found.",
            )

        new_request = AssistanceRequest(
            requester_id=payload.requester_id,
            category=payload.category,
            urgency=payload.urgency,
            status=RequestStatus.PENDING,
            title=payload.title,
            description=payload.description,
            latitude=payload.latitude,
            longitude=payload.longitude,
            location_description=payload.location_description,
        )

        self.session.add(new_request)
        await self.session.commit()
        await self.session.refresh(new_request)
        return new_request
