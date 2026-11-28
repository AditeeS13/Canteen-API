"""FastAPI routes for menu management."""

from fastapi import APIRouter, Depends, Request, Response, status

from src.models import MenuItem, MenuItemCreate, MenuItemUpdate
from src.services.menu_service import MenuService

router = APIRouter(prefix="/menu", tags=["Menu"])


def get_menu_service(request: Request) -> MenuService:
    """Retrieve MenuService from application state."""
    return request.app.state.menu_service


@router.get("", response_model=list[MenuItem])
def list_menu_items(
    service: MenuService = Depends(get_menu_service),
) -> list[MenuItem]:
    """List all menu items."""
    return service.list_items()


@router.get("/{item_id}", response_model=MenuItem)
def get_menu_item(
    item_id: str,
    service: MenuService = Depends(get_menu_service),
) -> MenuItem:
    """Retrieve a single menu item by ID."""
    return service.get_item(item_id)


@router.post("", response_model=MenuItem, status_code=status.HTTP_201_CREATED)
def create_menu_item(
    payload: MenuItemCreate,
    service: MenuService = Depends(get_menu_service),
) -> MenuItem:
    """Create a new menu item."""
    return service.create_item(payload)


@router.patch("/{item_id}", response_model=MenuItem)
def update_menu_item(
    item_id: str,
    payload: MenuItemUpdate,
    service: MenuService = Depends(get_menu_service),
) -> MenuItem:
    """Partially update an existing menu item."""
    return service.update_item(item_id, payload)


@router.delete("/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_menu_item(
    item_id: str,
    service: MenuService = Depends(get_menu_service),
) -> Response:
    """Delete a menu item by ID."""
    service.delete_item(item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
