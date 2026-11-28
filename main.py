"""Application entry point and factory for the CanteenFlow API."""

from pathlib import Path

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from src.config import PROJECT_ROOT, Settings
from src.models import (
    ConflictError,
    HealthResponse,
    MenuItem,
    NotFoundError,
    Order,
    StorageError,
    ValidationDomainError,
)
from src.routes import menu, orders
from src.services.menu_service import MenuService
from src.services.order_service import OrderService
from src.storage import JsonCollectionStore


def create_app(data_dir: Path | None = None) -> FastAPI:
    """Create and configure a CanteenFlow FastAPI application instance."""
    resolved_dir = (data_dir or (PROJECT_ROOT / "data")).resolve()
    settings = Settings(data_dir=resolved_dir)

    menu_store = JsonCollectionStore(
        file_path=settings.menu_path,
        root_key="items",
        item_model=MenuItem,
        id_field="item_id",
    )
    order_store = JsonCollectionStore(
        file_path=settings.orders_path,
        root_key="orders",
        item_model=Order,
        id_field="order_id",
    )

    menu_store.ensure_initialized()
    order_store.ensure_initialized()

    application = FastAPI(
        title="CanteenFlow API",
        description="Smart Canteen Ordering and Billing API (Academic Prototype)",
        version="1.0.0",
    )

    application.state.settings = settings
    application.state.menu_store = menu_store
    application.state.order_store = order_store
    application.state.menu_service = MenuService(menu_store)
    application.state.order_service = OrderService(order_store, menu_store, settings)

    @application.exception_handler(NotFoundError)
    async def not_found_handler(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_404_NOT_FOUND,
            content={"detail": str(exc)},
        )

    @application.exception_handler(ConflictError)
    async def conflict_handler(_: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={"detail": str(exc)},
        )

    @application.exception_handler(ValidationDomainError)
    async def validation_domain_handler(
        _: Request, exc: ValidationDomainError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": str(exc)},
        )

    @application.exception_handler(StorageError)
    async def storage_error_handler(_: Request, _exc: StorageError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Internal storage error."},
        )

    @application.get("/health", response_model=HealthResponse, tags=["Health"])
    def health_check() -> HealthResponse:
        """Simple liveness endpoint."""
        return HealthResponse(status="ok")

    application.include_router(menu.router)
    application.include_router(orders.router)

    return application


app = create_app()
