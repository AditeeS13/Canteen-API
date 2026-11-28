"""Automated tests for Order API endpoints, validation, and lifecycle transitions."""

from uuid import UUID

import pytest
from fastapi.testclient import TestClient


def test_create_single_item_order(seeded_client: TestClient) -> None:
    resp = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 2}]})
    assert resp.status_code == 201
    data = resp.json()
    UUID(data["order_id"], version=4)
    assert data["status"] == "Pending"
    assert len(data["items"]) == 1
    assert data["items"][0]["item_name"] == "Masala Dosa"
    assert data["items"][0]["unit_price"] == "100.00"
    assert data["items"][0]["quantity"] == 2


def test_create_multiple_item_order(seeded_client: TestClient) -> None:
    resp = seeded_client.post(
        "/orders",
        json={
            "items": [
                {"item_id": "M001", "quantity": 1},
                {"item_id": "M002", "quantity": 2},
            ]
        },
    )
    assert resp.status_code == 201
    assert len(resp.json()["items"]) == 2


def test_duplicate_item_ids_merge_quantities(seeded_client: TestClient) -> None:
    resp = seeded_client.post(
        "/orders",
        json={
            "items": [
                {"item_id": "M001", "quantity": 2},
                {"item_id": "M001", "quantity": 3},
            ]
        },
    )
    assert resp.status_code == 201
    items = resp.json()["items"]
    assert len(items) == 1
    assert items[0]["quantity"] == 5


def test_merged_quantity_above_1000_rejected(seeded_client: TestClient) -> None:
    resp = seeded_client.post(
        "/orders",
        json={
            "items": [
                {"item_id": "M001", "quantity": 600},
                {"item_id": "M001", "quantity": 401},
            ]
        },
    )
    assert resp.status_code == 422


def test_empty_order_rejected(seeded_client: TestClient) -> None:
    resp = seeded_client.post("/orders", json={"items": []})
    assert resp.status_code == 422


def test_unknown_menu_item_in_order_returns_404(seeded_client: TestClient) -> None:
    resp = seeded_client.post("/orders", json={"items": [{"item_id": "M999", "quantity": 1}]})
    assert resp.status_code == 404


def test_unavailable_menu_item_in_order_returns_409(seeded_client: TestClient) -> None:
    resp = seeded_client.post("/orders", json={"items": [{"item_id": "M009", "quantity": 1}]})
    assert resp.status_code == 409


@pytest.mark.parametrize("bad_qty", [0, -2, 1.5, True, False, "2", 1001])
def test_invalid_quantities_rejected(seeded_client: TestClient, bad_qty) -> None:
    resp = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": bad_qty}]})
    assert resp.status_code == 422


def test_unknown_order_id_returns_404(seeded_client: TestClient) -> None:
    assert seeded_client.get("/orders/non-existent-id").status_code == 404
    assert (
        seeded_client.patch("/orders/non-existent-id/status", json={"status": "Preparing"}).status_code
        == 404
    )


def test_list_and_retrieve_orders(seeded_client: TestClient) -> None:
    created = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 1}]}).json()
    list_resp = seeded_client.get("/orders")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    get_resp = seeded_client.get(f"/orders/{created['order_id']}")
    assert get_resp.status_code == 200
    assert get_resp.json()["order_id"] == created["order_id"]


def test_valid_status_lifecycle_to_completed(seeded_client: TestClient) -> None:
    oid = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 1}]}).json()["order_id"]
    for next_status in ("Preparing", "Ready", "Completed"):
        resp = seeded_client.patch(f"/orders/{oid}/status", json={"status": next_status})
        assert resp.status_code == 200
        assert resp.json()["status"] == next_status

    # Terminal state cannot transition further
    terminal_resp = seeded_client.patch(f"/orders/{oid}/status", json={"status": "Cancelled"})
    assert terminal_resp.status_code == 409


@pytest.mark.parametrize("initial_step", ["Pending", "Preparing"])
def test_cancellation_from_permitted_states_and_terminal_lock(
    seeded_client: TestClient, initial_step: str
) -> None:
    oid = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 1}]}).json()["order_id"]
    if initial_step == "Preparing":
        assert seeded_client.patch(f"/orders/{oid}/status", json={"status": "Preparing"}).status_code == 200

    cancel_resp = seeded_client.patch(f"/orders/{oid}/status", json={"status": "Cancelled"})
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "Cancelled"

    # Cancelled is terminal
    after_cancel = seeded_client.patch(f"/orders/{oid}/status", json={"status": "Preparing"})
    assert after_cancel.status_code == 409


@pytest.mark.parametrize(
    ("from_status", "to_status"),
    [
        ("Pending", "Ready"),
        ("Pending", "Completed"),
        ("Preparing", "Completed"),
        ("Ready", "Cancelled"),
        ("Ready", "Preparing"),
    ],
)
def test_invalid_status_transitions_return_409(
    seeded_client: TestClient, from_status: str, to_status: str
) -> None:
    oid = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 1}]}).json()["order_id"]
    if from_status in ("Preparing", "Ready"):
        seeded_client.patch(f"/orders/{oid}/status", json={"status": "Preparing"})
    if from_status == "Ready":
        seeded_client.patch(f"/orders/{oid}/status", json={"status": "Ready"})

    resp = seeded_client.patch(f"/orders/{oid}/status", json={"status": to_status})
    assert resp.status_code == 409


def test_failed_order_leaves_register_unchanged(seeded_client: TestClient) -> None:
    resp = seeded_client.post(
        "/orders",
        json={
            "items": [
                {"item_id": "M001", "quantity": 1},
                {"item_id": "M009", "quantity": 1},  # unavailable
            ]
        },
    )
    assert resp.status_code == 409
    assert seeded_client.get("/orders").json() == []


def test_order_remains_readable_after_menu_item_deletion(seeded_client: TestClient) -> None:
    oid = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 1}]}).json()["order_id"]
    assert seeded_client.delete("/menu/M001").status_code == 204
    get_resp = seeded_client.get(f"/orders/{oid}")
    assert get_resp.status_code == 200
    assert get_resp.json()["items"][0]["item_name"] == "Masala Dosa"
