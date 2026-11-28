"""Automated tests for Decimal billing calculations and historical snapshots."""

from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from src.config import Settings
from src.models import Order
from src.services.billing_service import generate_bill


@pytest.mark.parametrize(
    ("item_id", "quantity", "exp_sub", "exp_disc", "exp_tax", "exp_total"),
    [
        ("M001", 1, Decimal("100.00"), Decimal("0.00"), Decimal("5.00"), Decimal("105.00")),
        ("M010", 1, Decimal("499.99"), Decimal("0.00"), Decimal("25.00"), Decimal("524.99")),
        ("M001", 5, Decimal("500.00"), Decimal("50.00"), Decimal("22.50"), Decimal("472.50")),
        ("M003", 3, Decimal("540.00"), Decimal("54.00"), Decimal("24.30"), Decimal("510.30")),
    ],
)
def test_billing_cases_exact_decimal(
    seeded_client: TestClient,
    item_id: str,
    quantity: int,
    exp_sub: Decimal,
    exp_disc: Decimal,
    exp_tax: Decimal,
    exp_total: Decimal,
) -> None:
    oid = seeded_client.post(
        "/orders",
        json={"items": [{"item_id": item_id, "quantity": quantity}]},
    ).json()["order_id"]

    bill_resp = seeded_client.get(f"/orders/{oid}/bill")
    assert bill_resp.status_code == 200
    bill = bill_resp.json()

    # Verify decimal string serialization and exact Decimal equality
    assert isinstance(bill["subtotal"], str)
    assert isinstance(bill["discount_amount"], str)
    assert isinstance(bill["tax_amount"], str)
    assert isinstance(bill["final_total"], str)

    assert Decimal(bill["subtotal"]) == exp_sub
    assert Decimal(bill["discount_amount"]) == exp_disc
    assert Decimal(bill["tax_amount"]) == exp_tax
    assert Decimal(bill["final_total"]) == exp_total


def test_round_half_up_behaviour(seeded_client: TestClient) -> None:
    # M011 = 10.10; 5% of 10.10 = 0.505 -> ROUND_HALF_UP => 0.51
    oid = seeded_client.post("/orders", json={"items": [{"item_id": "M011", "quantity": 1}]}).json()["order_id"]
    bill = seeded_client.get(f"/orders/{oid}/bill").json()
    assert bill["subtotal"] == "10.10"
    assert bill["tax_amount"] == "0.51"
    assert bill["final_total"] == "10.61"


def test_historical_bill_unchanged_after_menu_updates(seeded_client: TestClient) -> None:
    oid = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 1}]}).json()["order_id"]
    seeded_client.patch("/menu/M001", json={"name": "Premium Dosa", "price": "250.00"})

    bill = seeded_client.get(f"/orders/{oid}/bill").json()
    assert bill["items"][0]["item_name"] == "Masala Dosa"
    assert bill["items"][0]["unit_price"] == "100.00"
    assert bill["final_total"] == "105.00"


def test_historical_bill_unchanged_after_config_rate_changes(seeded_client: TestClient) -> None:
    order_dict = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 5}]}).json()
    order_model = Order.model_validate(order_dict)

    modified_settings = Settings(
        discount_threshold=Decimal("1000.00"),
        discount_rate=Decimal("0.20"),
        simulated_tax_rate=Decimal("0.18"),
    )
    bill = generate_bill(order_model, modified_settings)
    assert bill.subtotal == Decimal("500.00")
    assert bill.discount_amount == Decimal("50.00")
    assert bill.tax_amount == Decimal("22.50")
    assert bill.final_total == Decimal("472.50")


def test_bill_unknown_order_returns_404(seeded_client: TestClient) -> None:
    assert seeded_client.get("/orders/missing-id/bill").status_code == 404
