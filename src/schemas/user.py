import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from src.models.user import UserRole


class UserBase(BaseModel):
    """Shared baseline attributes for user representations."""

    email: EmailStr = Field(..., description="Unique electronic mail address of the user")
    full_name: str = Field(
        ..., min_length=2, max_length=255, description="Full legal or operational name"
    )
    phone_number: str | None = Field(
        default=None, max_length=32, description="Contact phone number (E.164 format recommended)"
    )
    role: UserRole = Field(
        default=UserRole.VICTIM, description="Operational authorization role in disaster response"
    )


class UserCreate(UserBase):
    """Payload schema for registering a new user."""

    pass


class UserRead(UserBase):
    """Response schema representing an existing user."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID = Field(..., description="Unique universal identifier of the user")
    is_active: bool = Field(..., description="Soft-delete status indicator")
    created_at: datetime = Field(..., description="Timestamp of record creation (UTC)")
    updated_at: datetime = Field(..., description="Timestamp of last update (UTC)")
