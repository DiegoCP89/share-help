import uuid
from collections.abc import Sequence

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.user import User
from src.schemas.user import UserCreate


class UserService:
    """Domain service encapsulating business rules and persistence operations for users."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, user_id: uuid.UUID) -> User | None:
        """Retrieve an active user entity by unique identifier."""
        statement = select(User).where(User.id == user_id, User.is_active.is_(True))
        result = await self.session.execute(statement)
        return result.scalars().first()

    async def get_by_email(self, email: str) -> User | None:
        """Retrieve a user entity by electronic mail address regardless of active state."""
        statement = select(User).where(User.email == email)
        result = await self.session.execute(statement)
        return result.scalars().first()

    async def list_active_users(self, offset: int = 0, limit: int = 50) -> Sequence[User]:
        """Retrieve a paginated collection of active users."""
        statement = (
            select(User)
            .where(User.is_active.is_(True))
            .offset(offset)
            .limit(limit)
            .order_by(User.created_at.desc())
        )
        result = await self.session.execute(statement)
        return result.scalars().all()

    async def create_user(self, payload: UserCreate) -> User:
        """Register a new user entity enforcing unique electronic mail invariant."""
        existing_user = await self.get_by_email(payload.email)
        if existing_user is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"User with email '{payload.email}' already exists.",
            )

        new_user = User(
            email=payload.email,
            full_name=payload.full_name,
            phone_number=payload.phone_number,
            role=payload.role,
        )

        self.session.add(new_user)
        await self.session.commit()
        await self.session.refresh(new_user)
        return new_user
