import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from src.models.request import AssistanceCategory, RequestStatus, UrgencyLevel


class AssistanceRequestBase(BaseModel):
    """Shared baseline attributes for emergency assistance requests."""

    requester_id: uuid.UUID = Field(
        ...,
        description="Unique identifier of the user requesting assistance",
    )
    category: AssistanceCategory = Field(
        ...,
        description="Domain classification of the emergency aid needed",
    )
    urgency: UrgencyLevel = Field(
        default=UrgencyLevel.MEDIUM,
        description="Triage urgency level of the assistance request",
    )
    title: str = Field(
        ...,
        min_length=3,
        max_length=255,
        description="Short headline summarizing the emergency need",
    )
    description: str = Field(
        ...,
        min_length=5,
        max_length=2000,
        description="Detailed context, number of people affected, and specific needs",
    )
    latitude: Decimal | None = Field(
        default=None,
        ge=Decimal("-90"),
        le=Decimal("90"),
        max_digits=9,
        decimal_places=6,
        description="Geographic latitude coordinate (WGS84)",
    )
    longitude: Decimal | None = Field(
        default=None,
        ge=Decimal("-180"),
        le=Decimal("180"),
        max_digits=9,
        decimal_places=6,
        description="Geographic longitude coordinate (WGS84)",
    )
    location_description: str | None = Field(
        default=None,
        max_length=1000,
        description="Human-readable address, landmark, or access instructions",
    )


class AssistanceRequestCreate(AssistanceRequestBase):
    """Payload schema for submitting a new emergency assistance request."""

    pass


class AssistanceRequestRead(AssistanceRequestBase):
    """Response schema representing an existing emergency assistance request."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID = Field(..., description="Unique universal identifier of the request")
    status: RequestStatus = Field(
        ...,
        description="Current operational lifecycle stage of the request",
    )
    created_at: datetime = Field(..., description="Timestamp of record creation (UTC)")
    updated_at: datetime = Field(..., description="Timestamp of last update (UTC)")
