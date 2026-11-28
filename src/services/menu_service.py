"""Menu management business logic for CanteenFlow."""

from src.models import ConflictError, MenuItem, MenuItemCreate, MenuItemUpdate, NotFoundError
from src.storage import JsonCollectionStore


class MenuService:
    """Handles CRUD operations and business rules for menu items."""

    def __init__(self, store: JsonCollectionStore[MenuItem]) -> None:
        self.store = store

    def list_items(self) -> list[MenuItem]:
        """Return all menu items."""
        return self.store.read_all()

    def get_item(self, item_id: str) -> MenuItem:
        """Return a single menu item by ID or raise NotFoundError."""
        for item in self.store.read_all():
            if item.item_id == item_id:
                return item
        raise NotFoundError(f"Menu item '{item_id}' not found.")

    def create_item(self, payload: MenuItemCreate) -> MenuItem:
        """Create a new menu item, rejecting duplicate IDs."""

        def _mutator(items: list[MenuItem]) -> tuple[list[MenuItem], MenuItem]:
            if any(existing.item_id == payload.item_id for existing in items):
                raise ConflictError(f"Menu item '{payload.item_id}' already exists.")
            new_item = MenuItem(**payload.model_dump())
            return [*items, new_item], new_item

        return self.store.update_atomic(_mutator)

    def update_item(self, item_id: str, payload: MenuItemUpdate) -> MenuItem:
        """Partially update an existing menu item while keeping item_id immutable."""

        def _mutator(items: list[MenuItem]) -> tuple[list[MenuItem], MenuItem]:
            updated_list: list[MenuItem] = []
            updated_item: MenuItem | None = None
            updates = payload.model_dump(exclude_unset=True)

            for existing in items:
                if existing.item_id == item_id:
                    updated_item = existing.model_copy(update=updates)
                    updated_list.append(updated_item)
                else:
                    updated_list.append(existing)

            if updated_item is None:
                raise NotFoundError(f"Menu item '{item_id}' not found.")

            return updated_list, updated_item

        return self.store.update_atomic(_mutator)

    def delete_item(self, item_id: str) -> None:
        """Delete a menu item by ID or raise NotFoundError."""

        def _mutator(items: list[MenuItem]) -> tuple[list[MenuItem], None]:
            remaining = [item for item in items if item.item_id != item_id]
            if len(remaining) == len(items):
                raise NotFoundError(f"Menu item '{item_id}' not found.")
            return remaining, None

        self.store.update_atomic(_mutator)
