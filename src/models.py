"""Pydantic v2 data models, monetary types, and domain exceptions."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    PlainSerializer,
    StrictInt,
    field_validator,
    model_validator,
)


class StorageError(Exception):
    """Raised when JSON persistence or schema validation of stored data fails."""


class NotFoundError(Exception):
    """Raised when a requested menu item or order does not exist."""


class ConflictError(Exception):
    """Raised on duplicate IDs, unavailable items, or invalid status transitions."""


class ValidationDomainError(Exception):
    """Raised when a domain-level validation rule is violated."""


def _reject_bool(value: Any) -> Any:
    """Reject boolean values before Decimal coercion."""
    if isinstance(value, bool):
        raise ValueError("Boolean values are not allowed for numeric fields.")
    return value


def _strip_non_empty(value: str, field_name: str) -> str:
    """Strip surrounding whitespace and reject blank strings."""
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field_name} must not be empty or whitespace.")
    return cleaned


Price = Annotated[
    Decimal,
    BeforeValidator(_reject_bool),
    Field(gt=Decimal("0"), max_digits=10, decimal_places=2, allow_inf_nan=False),
    PlainSerializer(lambda v: f"{v:.2f}", return_type=str, when_used="json"),
]

Money = Annotated[
    Decimal,
    BeforeValidator(_reject_bool),
    Field(ge=Decimal("0"), max_digits=16, decimal_places=2, allow_inf_nan=False),
    PlainSerializer(lambda v: f"{v:.2f}", return_type=str, when_used="json"),
]

Rate = Annotated[
    Decimal,
    BeforeValidator(_reject_bool),
    Field(
        ge=Decimal("0"),
        le=Decimal("1"),
        max_digits=5,
        decimal_places=4,
        allow_inf_nan=False,
    ),
    PlainSerializer(lambda v: f"{v:.2f}", return_type=str, when_used="json"),
]

Quantity = Annotated[StrictInt, Field(ge=1, le=1000)]


class OrderStatus(str, Enum):
    """Supported lifecycle states for a canteen order."""

    PENDING = "Pending"
    PREPARING = "Preparing"
    READY = "Ready"
    COMPLETED = "Completed"
    CANCELLED = "Cancelled"


class MenuItemCreate(BaseModel):
    """Request payload for creating a menu item."""

    model_config = ConfigDict(extra="forbid")

    item_id: str
    name: str
    price: Price
    is_available: bool = True

    @field_validator("item_id")
    @classmethod
    def validate_item_id(cls, value: str) -> str:
        return _strip_non_empty(value, "item_id")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_non_empty(value, "name")


class MenuItemUpdate(BaseModel):
    """Request payload for partial updates to an existing menu item."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    price: Price | None = None
    is_available: bool | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _strip_non_empty(value, "name")

    @model_validator(mode="after")
    def validate_non_empty_and_no_explicit_nulls(self) -> "MenuItemUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        for field_name in self.model_fields_set:
            if getattr(self, field_name) is None:
                raise ValueError(f"{field_name} cannot be null.")
        return self


class MenuItem(BaseModel):
    """Persisted and response model for a menu item."""

    item_id: str
    name: str
    price: Price
    is_available: bool

    @field_validator("item_id")
    @classmethod
    def validate_item_id(cls, value: str) -> str:
        return _strip_non_empty(value, "item_id")

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _strip_non_empty(value, "name")


class OrderItemRequest(BaseModel):
    """Single item entry in an order creation request."""

    model_config = ConfigDict(extra="forbid")

    item_id: str
    quantity: Quantity

    @field_validator("item_id")
    @classmethod
    def validate_item_id(cls, value: str) -> str:
        return _strip_non_empty(value, "item_id")


class OrderCreate(BaseModel):
    """Request payload for creating an order."""

    model_config = ConfigDict(extra="forbid")

    items: list[OrderItemRequest] = Field(min_length=1)


class OrderItemSnapshot(BaseModel):
    """Order-time snapshot of an ordered menu item."""

    item_id: str
    item_name: str
    unit_price: Price
    quantity: Quantity

    @field_validator("item_id")
    @classmethod
    def validate_item_id(cls, value: str) -> str:
        return _strip_non_empty(value, "item_id")

    @field_validator("item_name")
    @classmethod
    def validate_item_name(cls, value: str) -> str:
        return _strip_non_empty(value, "item_name")


class OrderStatusUpdate(BaseModel):
    """Request payload for updating an order's lifecycle status."""

    model_config = ConfigDict(extra="forbid")

    status: OrderStatus


class Order(BaseModel):
    """Persisted and response model for a canteen order."""

    order_id: str
    status: OrderStatus
    created_at: datetime
    items: list[OrderItemSnapshot] = Field(min_length=1)
    discount_threshold: Money
    discount_rate: Rate
    simulated_tax_rate: Rate

    @field_validator("order_id")
    @classmethod
    def validate_order_id(cls, value: str) -> str:
        return _strip_non_empty(value, "order_id")


class BillLineItem(BaseModel):
    """Single line item on an itemised bill."""

    item_id: str
    item_name: str
    unit_price: Price
    quantity: Quantity
    line_total: Money


class BillResponse(BaseModel):
    """Itemised bill response generated from an order snapshot."""

    order_id: str
    created_at: datetime
    status: OrderStatus
    currency: str
    items: list[BillLineItem]
    subtotal: Money
    discount_rate: Rate
    discount_amount: Money
    discounted_subtotal: Money
    tax_rate: Rate
    tax_amount: Money
    final_total: Money
    rounding_policy: str
    disclaimer: str


class HealthResponse(BaseModel):
    """Liveness response for GET /health."""

    status: str
