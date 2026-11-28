"""Shared pytest fixtures for isolated CanteenFlow API testing."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from main import create_app


@pytest.fixture()
def isolated_data_dir(tmp_path: Path) -> Path:
    """Provide an isolated temporary data directory per test."""
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir


@pytest.fixture()
def client(isolated_data_dir: Path) -> TestClient:
    """Provide a TestClient backed by an empty isolated data directory."""
    app = create_app(data_dir=isolated_data_dir)
    return TestClient(app)


@pytest.fixture()
def seeded_client(client: TestClient) -> TestClient:
    """Provide a TestClient pre-populated with representative menu items."""
    sample_items = [
        {"item_id": "M001", "name": "Masala Dosa", "price": "100.00", "is_available": True},
        {"item_id": "M002", "name": "Veg Pulao", "price": "120.00", "is_available": True},
        {"item_id": "M003", "name": "Paneer Butter Masala", "price": "180.00", "is_available": True},
        {"item_id": "M009", "name": "Chole Bhature", "price": "110.00", "is_available": False},
        {"item_id": "M010", "name": "Boundary Thali", "price": "499.99", "is_available": True},
        {"item_id": "M011", "name": "Half-Up Chai", "price": "10.10", "is_available": True},
    ]
    for item in sample_items:
        resp = client.post("/menu", json=item)
        assert resp.status_code == 201
    return client
