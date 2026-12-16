import uuid
from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.core.security import require_write_api_key
from src.db.session import get_db_session
from src.schemas.user import UserCreate, UserRead
from src.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


def get_user_service(
    session: Annotated[AsyncSession, Depends(get_db_session)],
) -> UserService:
    """Dependency factory providing an initialized UserService instance."""
    return UserService(session)


# Type aliases for clean, reusable dependency injection
UserServiceDep = Annotated[UserService, Depends(get_user_service)]


@router.post(
    "",
    dependencies=[Depends(require_write_api_key)],
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new disaster response user",
    description="Registers an identity entity in the system, validating uniqueness of email.",
)
async def create_user(
    payload: UserCreate,
    service: UserServiceDep,
) -> UserRead:
    """Create a new user ensuring business rules and uniqueness invariants."""
    user = await service.create_user(payload)
    return UserRead.model_validate(user)


@router.get(
    "/{user_id}",
    response_model=UserRead,
    status_code=status.HTTP_200_OK,
    summary="Get user profile by identifier",
    description="Fetches an active user entity by UUID. Returns 404 if not found.",
)
async def get_user_by_id(
    user_id: uuid.UUID,
    service: UserServiceDep,
) -> UserRead:
    """Retrieve an active user by their universal identifier."""
    user = await service.get_by_id(user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"User with identifier '{user_id}' was not found.",
        )
    return UserRead.model_validate(user)


@router.get(
    "",
    response_model=list[UserRead],
    status_code=status.HTTP_200_OK,
    summary="List active users",
    description="Returns a paginated list of active users sorted by creation date descending.",
)
async def list_users(
    service: UserServiceDep,
    offset: Annotated[int, Query(ge=0, description="Number of initial records to skip")] = 0,
    limit: Annotated[
        int, Query(ge=1, le=100, description="Maximum number of records to return")
    ] = 50,
) -> Sequence[UserRead]:
    """List active users with pagination constraints."""
    users = await service.list_active_users(offset=offset, limit=limit)
    return [UserRead.model_validate(u) for u in users]
