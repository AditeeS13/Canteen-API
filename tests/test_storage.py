"""Automated tests for JSON persistence, error handling, restart survival, and concurrency."""

from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from main import create_app
from src.models import MenuItem, StorageError
from src.storage import JsonCollectionStore


def test_missing_json_files_initialize_on_startup(isolated_data_dir: Path) -> None:
    menu_file = isolated_data_dir / "menu.json"
    orders_file = isolated_data_dir / "orders.json"
    assert not menu_file.exists()
    assert not orders_file.exists()

    create_app(data_dir=isolated_data_dir)
    assert json.loads(menu_file.read_text(encoding="utf-8")) == {"items": []}
    assert json.loads(orders_file.read_text(encoding="utf-8")) == {"orders": []}


def test_existing_valid_json_preserved_on_startup(isolated_data_dir: Path) -> None:
    menu_file = isolated_data_dir / "menu.json"
    original = {"items": [{"item_id": "M1", "name": "Tea", "price": "15.00", "is_available": True}]}
    menu_file.write_text(json.dumps(original), encoding="utf-8")

    app = create_app(data_dir=isolated_data_dir)
    client = TestClient(app)
    assert client.get("/menu").json() == original["items"]


@pytest.mark.parametrize(
    "bad_content",
    [
        "",
        "{invalid json",
        json.dumps([1, 2, 3]),
        json.dumps({"wrong_key": []}),
        json.dumps({"items": [{"item_id": "M1", "name": "Bad", "price": "-5.00", "is_available": True}]}),
        json.dumps(
            {
                "items": [
                    {"item_id": "M1", "name": "A", "price": "10.00", "is_available": True},
                    {"item_id": "M1", "name": "B", "price": "20.00", "is_available": True},
                ]
            }
        ),
    ],
)
def test_invalid_existing_json_rejected_without_overwriting(
    isolated_data_dir: Path, bad_content: str
) -> None:
    menu_file = isolated_data_dir / "menu.json"
    menu_file.write_text(bad_content, encoding="utf-8")

    store = JsonCollectionStore(menu_file, "items", MenuItem, "item_id")
    with pytest.raises(StorageError):
        store.read_all()

    assert menu_file.read_text(encoding="utf-8") == bad_content


def test_failed_os_replace_preserves_original_and_cleans_temp(
    isolated_data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    menu_file = isolated_data_dir / "menu.json"
    store = JsonCollectionStore(menu_file, "items", MenuItem, "item_id")
    initial = [MenuItem(item_id="M1", name="Tea", price="15.00", is_available=True)]
    store.write_all(initial)
    original_text = menu_file.read_text(encoding="utf-8")

    def failing_replace(_src, _dst):
        raise OSError("Simulated disk replace failure")

    monkeypatch.setattr("src.storage.os.replace", failing_replace)

    with pytest.raises(StorageError):
        store.write_all([MenuItem(item_id="M2", name="Coffee", price="25.00", is_available=True)])

    assert menu_file.read_text(encoding="utf-8") == original_text
    assert list(isolated_data_dir.glob("*.tmp")) == []


def test_storage_exception_returns_safe_http_500(isolated_data_dir: Path) -> None:
    app = create_app(data_dir=isolated_data_dir)
    (isolated_data_dir / "menu.json").write_text("{corrupt", encoding="utf-8")

    client = TestClient(app)
    resp = client.get("/menu")
    assert resp.status_code == 500
    body = resp.json()
    assert body == {"detail": "Internal storage error."}
    assert str(isolated_data_dir) not in body["detail"]


def test_orders_persist_across_independent_app_instances(isolated_data_dir: Path) -> None:
    client1 = TestClient(create_app(data_dir=isolated_data_dir))
    client1.post("/menu", json={"item_id": "M1", "name": "Dosa", "price": "80.00"})
    created = client1.post("/orders", json={"items": [{"item_id": "M1", "quantity": 2}]}).json()
    oid = created["order_id"]

    client2 = TestClient(create_app(data_dir=isolated_data_dir))
    fetched = client2.get(f"/orders/{oid}")
    assert fetched.status_code == 200
    assert fetched.json()["order_id"] == oid
    assert fetched.json()["items"][0]["item_name"] == "Dosa"


def test_shared_locks_across_store_instances_same_path(isolated_data_dir: Path) -> None:
    path_a = isolated_data_dir / "orders.json"
    path_b = isolated_data_dir / "." / "orders.json"
    assert JsonCollectionStore._get_lock(path_a.resolve()) is JsonCollectionStore._get_lock(path_b.resolve())


def test_concurrent_order_creation_single_process(seeded_client: TestClient) -> None:
    total_requests = 12

    def place_order(_idx: int) -> tuple[int, str]:
        resp = seeded_client.post("/orders", json={"items": [{"item_id": "M001", "quantity": 1}]})
        return resp.status_code, resp.json()["order_id"]

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(place_order, range(total_requests)))

    assert all(status_code == 201 for status_code, _ in results)
    order_ids = [oid for _, oid in results]
    assert len(set(order_ids)) == total_requests

    persisted_orders = seeded_client.get("/orders").json()
    assert len(persisted_orders) == total_requests
