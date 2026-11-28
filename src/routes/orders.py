"""FastAPI routes for order management and itemised billing."""

from fastapi import APIRouter, Depends, Request, status

from src.config import Settings
from src.models import BillResponse, Order, OrderCreate, OrderStatusUpdate
from src.services.billing_service import generate_bill
from src.services.order_service import OrderService

router = APIRouter(prefix="/orders", tags=["Orders"])


def get_order_service(request: Request) -> OrderService:
    """Retrieve OrderService from application state."""
    return request.app.state.order_service


def get_settings(request: Request) -> Settings:
    """Retrieve Settings from application state."""
    return request.app.state.settings


@router.post("", response_model=Order, status_code=status.HTTP_201_CREATED)
def create_order(
    payload: OrderCreate,
    service: OrderService = Depends(get_order_service),
) -> Order:
    """Create a new order (HTTP 201 indicates resource creation, not payment)."""
    return service.create_order(payload)


@router.get("", response_model=list[Order])
def list_orders(
    service: OrderService = Depends(get_order_service),
) -> list[Order]:
    """List all orders."""
    return service.list_orders()


@router.get("/{order_id}", response_model=Order)
def get_order(
    order_id: str,
    service: OrderService = Depends(get_order_service),
) -> Order:
    """Retrieve a single order by ID."""
    return service.get_order(order_id)


@router.patch("/{order_id}/status", response_model=Order)
def update_order_status(
    order_id: str,
    payload: OrderStatusUpdate,
    service: OrderService = Depends(get_order_service),
) -> Order:
    """Update an order's lifecycle status."""
    return service.update_status(order_id, payload.status)


@router.get("/{order_id}/bill", response_model=BillResponse)
def get_order_bill(
    order_id: str,
    service: OrderService = Depends(get_order_service),
    settings: Settings = Depends(get_settings),
) -> BillResponse:
    """Generate and return the itemised bill for an order."""
    order = service.get_order(order_id)
    return generate_bill(order, settings)
