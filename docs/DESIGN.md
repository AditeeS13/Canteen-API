# System Design — CanteenFlow API

## 1. Architecture Overview

CanteenFlow follows a strict layered architecture:

`Client / Swagger UI → FastAPI routes → Pydantic validation → Business services → JSON storage → Response serialization`

```mermaid
flowchart LR
    C["Client / Swagger UI"] --> R["FastAPI Routes (src/routes/)"]
    R --> V["Pydantic v2 Models (src/models.py)"]
    V --> S["Business Services (src/services/)"]
    S --> ST["JsonCollectionStore (src/storage.py)"]
    ST --> F["JSON Files (data/menu.json, data/orders.json)"]
    S --> V
    V --> R
    R --> C
```

---

## 2. Module Responsibilities

| Module | Responsibility |
| :--- | :--- |
| `main.py` | `create_app(data_dir)` factory, `app` export, `GET /health`, `app.state` wiring, and domain exception handlers (`404`, `409`, `422`, `500`). |
| `src/config.py` | Immutable `Settings` dataclass resolving `data_dir` relative to `PROJECT_ROOT`, billing constants, and generic tax disclaimer. |
| `src/models.py` | Pydantic v2 request/persisted/response models (`Price`, `Money`, `Rate`, `Quantity`), `extra="forbid"` request guards, and domain exceptions. |
| `src/storage.py` | `JsonCollectionStore` providing path-keyed `threading.RLock`, schema/duplicate-ID validation on read, and atomic `os.replace` writes. |
| `src/services/menu_service.py` | Menu CRUD, duplicate-ID (`409`) checks, immutable `item_id` partial updates, and not-found (`404`) checks. |
| `src/services/order_service.py` | Duplicate item merging (max `1000`), availability/existence validation, `UUID4` + UTC timestamps, item/rate snapshots, and status transitions. |
| `src/services/billing_service.py` | Pure `Decimal` + `ROUND_HALF_UP` bill calculation from order snapshots. |
| `src/routes/menu.py` & `orders.py` | Thin HTTP routers retrieving services/settings from `request.app.state`. |

---

## 3. Key Technical Design Decisions

1. **Application Factory & Dependency Injection:** `create_app(data_dir: Path | None = None)` attaches `settings`, `menu_store`, `order_store`, `menu_service`, and `order_service` to `app.state`. Routes retrieve them via `request.app.state`, enabling isolated `tmp_path` testing without touching `data/`.
2. **Monetary Type Separation:** `Price` (`> 0`, 10 digits, 2 dp), `Money` (`>= 0`, 16 digits, 2 dp, allowing `0.00` discounts), `Rate` (`0..1`), and `Quantity` (`StrictInt`, `1..1000`) all reject `bool` inputs and serialize money as decimal strings.
3. **Historical Snapshots:** `Order` stores `OrderItemSnapshot` (`item_id`, `item_name`, `unit_price`, `quantity`) plus `discount_threshold`, `discount_rate`, and `simulated_tax_rate` at creation time so historical bills never change after menu edits or config updates.
4. **Domain Exception Mapping:** `NotFoundError → 404`, `ConflictError → 409`, `ValidationDomainError → 422`, `StorageError → 500` (generic message without exposing filesystem paths).

---

## 4. Behavioral Diagrams

### Order Creation Sequence
```mermaid
sequenceDiagram
    participant Client
    participant Route as POST /orders
    participant Service as OrderService
    participant MenuStore as menu.json Store
    participant OrderStore as orders.json Store

    Client->>Route: OrderCreate JSON
    Route->>Service: create_order(payload)
    Service->>Service: Merge duplicate item_ids (<= 1000)
    Service->>MenuStore: read_all()
    MenuStore-->>Service: MenuItem list
    Service->>Service: Validate all items exist & available
    Service->>Service: Build UUID4, UTC timestamp, snapshots
    Service->>OrderStore: update_atomic(append order)
    OrderStore-->>Service: Persisted Order
    Service-->>Route: Order
    Route-->>Client: 201 Created (Order JSON)
```

### Order Status State Machine
```mermaid
stateDiagram-v2
    [*] --> Pending
    Pending --> Preparing
    Pending --> Cancelled
    Preparing --> Ready
    Preparing --> Cancelled
    Ready --> Completed
    Completed --> [*]
    Cancelled --> [*]
```

### JSON Persistence Workflow
```mermaid
flowchart TD
    A["Acquire path-keyed RLock"] --> B{"File exists?"}
    B -- No --> C["Write empty root JSON atomically"]
    B -- Yes --> D["Read & parse JSON"]
    C --> D
    D -- "Error / Invalid Schema / Duplicate ID" --> E["Raise StorageError (HTTP 500); original file untouched"]
    D -- Valid --> F["Apply mutator in memory"]
    F --> G["Write same-dir .tmp file + flush + os.fsync"]
    G --> H["os.replace(.tmp, target)"]
    H -- OSError --> I["Unlink .tmp if present; raise StorageError"]
    H -- Success --> J["Release RLock"]
```

---

## 5. Design Limitations

- **Single-process thread safety only:** `threading.RLock` protects concurrent threads in one Python process; running multiple Uvicorn workers (`--workers > 1`) or external processes introduces lost-update risks.
- **No cross-file ACID transactions:** `menu.json` and `orders.json` are independent files without multi-file locking or rollback.
- **Whole-file I/O overhead:** Every read/write parses or serializes the entire JSON file.
- **Crash durability limits:** `flush()`, `os.fsync()`, and `os.replace()` reduce partial-write corruption but do not provide database WAL-grade durability.
- **Academic prototype boundaries:** No authentication, no payment gateway, and simulated tax is not statutory GST.
