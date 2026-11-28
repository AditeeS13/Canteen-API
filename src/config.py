"""Application configuration and academic billing constants for CanteenFlow."""

from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

PROJECT_ROOT: Path = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    """Immutable application configuration."""

    data_dir: Path = PROJECT_ROOT / "data"
    menu_filename: str = "menu.json"
    orders_filename: str = "orders.json"
    currency: str = "INR"
    discount_threshold: Decimal = Decimal("500.00")
    discount_rate: Decimal = Decimal("0.10")
    simulated_tax_rate: Decimal = Decimal("0.05")
    rounding_policy: str = "ROUND_HALF_UP (2 decimal places)"
    tax_disclaimer: str = (
        "Simulated academic tax for prototype use only; not statutory GST."
    )

    @property
    def menu_path(self) -> Path:
        """Return the resolved path to the menu JSON file."""
        return self.data_dir / self.menu_filename

    @property
    def orders_path(self) -> Path:
        """Return the resolved path to the orders JSON file."""
        return self.data_dir / self.orders_filename
