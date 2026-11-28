"""Order management and status lifecycle logic for CanteenFlow."""

from datetime import datetime, timezone
from uuid import uuid4

from src.config import Settings
from src.models import (
    ConflictError,
    MenuItem,
    NotFoundError,
    Order,
    OrderCreate,
    OrderItemSnapshot,
    OrderStatus,
    ValidationDomainError,
)
from src.storage import JsonCollectionStore

MAX_ITEM_QUANTITY = 1000

ALLOWED_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PENDING: {OrderStatus.PREPARING, OrderStatus.CANCELLED},
    OrderStatus.PREPARING: {OrderStatus.READY, OrderStatus.CANCELLED},
    OrderStatus.READY: {OrderStatus.COMPLETED},
    OrderStatus.COMPLETED: set(),
    OrderStatus.CANCELLED: set(),
}


class OrderService:
    """Handles order creation, retrieval, and lifecycle transitions."""

    def __init__(
        self,
        order_store: JsonCollectionStore[Order],
        menu_store: JsonCollectionStore[MenuItem],
        settings: Settings,
    ) -> None:
        self.order_store = order_store
        self.menu_store = menu_store
        self.settings = settings

    def create_order(self, payload: OrderCreate) -> Order:
        """Validate all items, merge duplicate IDs, snapshot prices, and persist order."""
        merged_quantities: dict[str, int] = {}
        for entry in payload.items:
            new_qty = merged_quantities.get(entry.item_id, 0) + entry.quantity
            if new_qty > MAX_ITEM_QUANTITY:
                raise ValidationDomainError(
                    f"Merged quantity for '{entry.item_id}' exceeds maximum of {MAX_ITEM_QUANTITY}."
                )
            merged_quantities[entry.item_id] = new_qty

        menu_lookup = {item.item_id: item for item in self.menu_store.read_all()}

        snapshots: list[OrderItemSnapshot] = []
        for item_id, quantity in merged_quantities.items():
            menu_item = menu_lookup.get(item_id)
            if menu_item is None:
                raise NotFoundError(f"Menu item '{item_id}' not found.")
            if not menu_item.is_available:
                raise ConflictError(f"Menu item '{item_id}' is currently unavailable.")
            snapshots.append(
                OrderItemSnapshot(
                    item_id=menu_item.item_id,
                    item_name=menu_item.name,
                    unit_price=menu_item.price,
                    quantity=quantity,
                )
            )

        new_order = Order(
            order_id=str(uuid4()),
            status=OrderStatus.PENDING,
            created_at=datetime.now(timezone.utc),
            items=snapshots,
            discount_threshold=self.settings.discount_threshold,
            discount_rate=self.settings.discount_rate,
            simulated_tax_rate=self.settings.simulated_tax_rate,
        )

        def _mutator(orders: list[Order]) -> tuple[list[Order], Order]:
            return [*orders, new_order], new_order

        return self.order_store.update_atomic(_mutator)

    def list_orders(self) -> list[Order]:
        """Return all persisted orders."""
        return self.order_store.read_all()

    def get_order(self, order_id: str) -> Order:
        """Return a single order by ID or raise NotFoundError."""
        for order in self.order_store.read_all():
            if order.order_id == order_id:
                return order
        raise NotFoundError(f"Order '{order_id}' not found.")

    def update_status(self, order_id: str, new_status: OrderStatus) -> Order:
        """Transition an order's status if allowed by the lifecycle rules."""

        def _mutator(orders: list[Order]) -> tuple[list[Order], Order]:
            updated_orders: list[Order] = []
            updated_order: Order | None = None

            for existing in orders:
                if existing.order_id == order_id:
                    allowed = ALLOWED_TRANSITIONS[existing.status]
                    if new_status not in allowed:
                        raise ConflictError(
                            f"Cannot transition order from '{existing.status.value}' to '{new_status.value}'."
                        )
                    updated_order = existing.model_copy(update={"status": new_status})
                    updated_orders.append(updated_order)
                else:
                    updated_orders.append(existing)

            if updated_order is None:
                raise NotFoundError(f"Order '{order_id}' not found.")

            return updated_orders, updated_order

        return self.order_store.update_atomic(_mutator)
