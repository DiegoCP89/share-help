import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from src.models.allocation import AllocationStatus


class AllocationBase(BaseModel):
    """Shared baseline attributes binding relief resources to assistance requests."""

    request_id: uuid.UUID = Field(
        ...,
        description="Unique identifier of the target assistance request",
    )
    resource_id: uuid.UUID = Field(
        ...,
        description="Unique identifier of the relief resource being allocated",
    )
    coordinator_id: uuid.UUID = Field(
        ...,
        description="Unique identifier of the coordinator authorizing the allocation",
    )
    allocated_quantity: Decimal = Field(
        ...,
        gt=Decimal("0"),
        max_digits=12,
        decimal_places=2,
        description="Exact supply or service quantity reserved for this request",
    )
    notes: str | None = Field(
        default=None,
        max_length=2000,
        description="Optional logistics, dispatch, or handoff instructions",
    )


class AllocationCreate(AllocationBase):
    """Payload schema for creating a new resource allocation."""

    pass


class AllocationRead(AllocationBase):
    """Response schema representing an existing resource allocation."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID = Field(..., description="Unique universal identifier of the allocation")
    status: AllocationStatus = Field(
        ...,
        description="Current operational lifecycle stage of the allocation",
    )
    created_at: datetime = Field(..., description="Timestamp of record creation (UTC)")
    updated_at: datetime = Field(..., description="Timestamp of last update (UTC)")
