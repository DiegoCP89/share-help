import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from src.models.resource import ResourceCategory, ResourceStatus


class ResourceBase(BaseModel):
    """Shared baseline attributes for disaster relief resource representations."""

    donor_id: uuid.UUID = Field(
        ...,
        description="Unique identifier of the donor or volunteer offering the resource",
    )
    category: ResourceCategory = Field(
        ...,
        description="Operational classification of the relief resource",
    )
    item_name: str = Field(
        ...,
        min_length=2,
        max_length=255,
        description="Descriptive name of the supply or service",
    )
    total_quantity: Decimal = Field(
        ...,
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        description="Total physical or service quantity offered",
    )
    unit_of_measure: str = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Measurement unit (e.g., liters, boxes, hours, USD)",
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
        description="Human-readable address, landmark, or staging area description",
    )


class ResourceCreate(ResourceBase):
    """Payload schema for registering a new relief resource."""

    pass


class ResourceRead(ResourceBase):
    """Response schema representing an existing relief resource."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID = Field(..., description="Unique universal identifier of the resource")
    available_quantity: Decimal = Field(
        ...,
        description="Remaining unallocated quantity currently available",
    )
    status: ResourceStatus = Field(
        ...,
        description="Current lifecycle state of the resource",
    )
    created_at: datetime = Field(..., description="Timestamp of record creation (UTC)")
    updated_at: datetime = Field(..., description="Timestamp of last update (UTC)")
