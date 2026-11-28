"""Automated tests for Menu API endpoints and validation rules."""

import pytest
from fastapi.testclient import TestClient


def test_health_check(client: TestClient) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_list_get_menu_item(client: TestClient) -> None:
    payload = {"item_id": "M101", "name": "Idli Sambar", "price": "45.50", "is_available": True}
    create_resp = client.post("/menu", json=payload)
    assert create_resp.status_code == 201
    assert create_resp.json() == payload

    list_resp = client.get("/menu")
    assert list_resp.status_code == 200
    assert list_resp.json() == [payload]

    get_resp = client.get("/menu/M101")
    assert get_resp.status_code == 200
    assert get_resp.json() == payload


def test_partial_menu_update(seeded_client: TestClient) -> None:
    patch_resp = seeded_client.patch("/menu/M001", json={"price": "105.00", "is_available": False})
    assert patch_resp.status_code == 200
    data = patch_resp.json()
    assert data["item_id"] == "M001"
    assert data["name"] == "Masala Dosa"
    assert data["price"] == "105.00"
    assert data["is_available"] is False


def test_delete_menu_item_returns_empty_204(seeded_client: TestClient) -> None:
    del_resp = seeded_client.delete("/menu/M001")
    assert del_resp.status_code == 204
    assert del_resp.content == b""

    get_resp = seeded_client.get("/menu/M001")
    assert get_resp.status_code == 404


def test_duplicate_menu_id_returns_409(seeded_client: TestClient) -> None:
    resp = seeded_client.post(
        "/menu",
        json={"item_id": "M001", "name": "Duplicate Dosa", "price": "50.00"},
    )
    assert resp.status_code == 409


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/menu/UNKNOWN", None),
        ("PATCH", "/menu/UNKNOWN", {"name": "New Name"}),
        ("DELETE", "/menu/UNKNOWN", None),
    ],
)
def test_unknown_menu_id_returns_404(
    client: TestClient, method: str, path: str, body: dict | None
) -> None:
    resp = client.request(method, path, json=body)
    assert resp.status_code == 404


@pytest.mark.parametrize(
    ("item_id", "name"),
    [
        ("", "Valid Name"),
        ("   ", "Valid Name"),
        ("M200", ""),
        ("M200", "   "),
    ],
)
def test_blank_id_or_name_rejected(client: TestClient, item_id: str, name: str) -> None:
    resp = client.post("/menu", json={"item_id": item_id, "name": name, "price": "25.00"})
    assert resp.status_code == 422


@pytest.mark.parametrize(
    "bad_price",
    ["0", "0.00", "-10.00", "12.345", "123456789.12", True, False, "NaN", "Infinity"],
)
def test_invalid_prices_rejected(client: TestClient, bad_price) -> None:
    resp = client.post(
        "/menu",
        json={"item_id": "M201", "name": "Bad Price Item", "price": bad_price},
    )
    assert resp.status_code == 422


def test_unexpected_fields_rejected(client: TestClient) -> None:
    resp = client.post(
        "/menu",
        json={"item_id": "M202", "name": "Extra", "price": "20.00", "category": "snacks"},
    )
    assert resp.status_code == 422


def test_empty_patch_payload_rejected(seeded_client: TestClient) -> None:
    resp = seeded_client.patch("/menu/M001", json={})
    assert resp.status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        {"name": None},
        {"price": None},
        {"is_available": None},
    ],
)
def test_explicit_null_in_patch_rejected(seeded_client: TestClient, payload: dict) -> None:
    resp = seeded_client.patch("/menu/M001", json=payload)
    assert resp.status_code == 422


def test_menu_item_id_cannot_be_modified(seeded_client: TestClient) -> None:
    resp = seeded_client.patch("/menu/M001", json={"item_id": "M999", "name": "Renamed"})
    assert resp.status_code == 422
