# CanteenFlow API

**Release:** `v1.0.0`  
**Case Study:** MCA Python Programming Case Study 02 — Smart Canteen Ordering and Billing API

> **Academic Prototype Notice:** CanteenFlow is a local academic teaching prototype built for demonstrating REST API design, Pydantic validation, `Decimal` monetary arithmetic, and atomic JSON file persistence. It is **not** a production restaurant management platform, does **not** process real payments, and does **not** implement statutory GST compliance.

---

## Problem Statement

Campus canteens often struggle with manual order tracking, inconsistent pricing after menu updates, and floating-point rounding errors in billing. CanteenFlow provides a modular REST API to manage menu items, validate and persist orders with order-time price/rule snapshots, enforce order lifecycle transitions, and generate itemised bills.

## Project Objectives

- Maintain strict separation of concerns across HTTP routes, Pydantic validation models, business services, and JSON persistence.
- Enforce exact `Decimal` monetary calculations with `ROUND_HALF_UP` rounding.
- Preserve historical order bills across menu price/name updates and billing-rule changes.
- Provide safe single-process JSON persistence with atomic file replacement and automated `pytest` verification.

## Key Features

- **Menu Management:** Create, list, retrieve, partially update (`PATCH`), and delete menu items with immutable IDs.
- **Order Management:** Create orders with duplicate-item merging (capped at `1000` units per item per order), `UUID4` IDs, UTC timestamps, and order-time snapshots.
- **Lifecycle Enforcement:** `Pending → Preparing → Ready → Completed`, with `Cancelled` permitted from `Pending` or `Preparing`.
- **Itemised Billing:** `Decimal`-based subtotal, conditional `10%` discount (for subtotals `>= INR 500.00`), `5%` simulated academic tax on discounted subtotal, and `ROUND_HALF_UP` to 2 decimal places.
- **Interactive API Docs:** Built-in Swagger UI at `/docs` and OpenAPI schema at `/openapi.json`.

## Technology Stack

- **Python:** Tested on `Python 3.15.2` (designed for Python 3.12+)
- **Web Framework:** `fastapi==0.165.0`
- **Validation:** `pydantic==2.14.4`
- **ASGI Server:** `uvicorn==0.54.0`
- **Testing:** `pytest==8.4.2`, `httpx==0.29.0`, `FastAPI TestClient`
- **Persistence & Math:** Python standard library (`json`, `os`, `tempfile`, `threading`, `decimal`, `uuid`, `datetime`)

## Prerequisites

- Python 3.12 or higher (`python3 --version`)
- `pip` and `venv` module

## Setup & Installation

### macOS / Linux
```bash
cd CanteenFlow
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

### Windows (PowerShell)
```powershell
cd CanteenFlow
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Running the Application

```bash
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **OpenAPI JSON:** `http://127.0.0.1:8000/openapi.json`
- **Health Check:** `http://127.0.0.1:8000/health`

## API Endpoint Reference (11 Operations)

| Method | Path | Description | Success Code |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Liveness check | `200 OK` |
| `GET` | `/menu` | List all menu items | `200 OK` |
| `GET` | `/menu/{item_id}` | Retrieve a menu item | `200 OK` |
| `POST` | `/menu` | Create a new menu item | `201 Created` |
| `PATCH` | `/menu/{item_id}` | Partially update a menu item | `200 OK` |
| `DELETE` | `/menu/{item_id}` | Delete a menu item (empty body) | `204 No Content` |
| `POST` | `/orders` | Create an order *(resource created, not payment)* | `201 Created` |
| `GET` | `/orders` | List all orders | `200 OK` |
| `GET` | `/orders/{order_id}` | Retrieve an order | `200 OK` |
| `PATCH` | `/orders/{order_id}/status` | Update order lifecycle status | `200 OK` |
| `GET` | `/orders/{order_id}/bill` | Retrieve itemised bill | `200 OK` |

### Sample Request & Response (`POST /orders` & `GET /orders/{order_id}/bill`)

**Request (`POST /orders`):**
```json
{
  "items": [
    { "item_id": "M003", "quantity": 3 }
  ]
}
```

**Response (`GET /orders/{order_id}/bill` — see `outputs/sample_bill.json`):**
```json
{
  "order_id": "2c852e89-...",
  "status": "Pending",
  "currency": "INR",
  "subtotal": "540.00",
  "discount_rate": "0.10",
  "discount_amount": "54.00",
  "discounted_subtotal": "486.00",
  "tax_rate": "0.05",
  "tax_amount": "24.30",
  "final_total": "510.30",
  "rounding_policy": "ROUND_HALF_UP (2 decimal places)",
  "disclaimer": "Simulated academic tax for prototype use only; not statutory GST."
}
```

## Billing Algorithm

All monetary calculations use `decimal.Decimal` with `ROUND_HALF_UP` to `0.01`:
1. `line_total = round(unit_price * quantity)`
2. `subtotal = sum(line_total)`
3. `discount_amount = round(subtotal * 0.10)` if `subtotal >= 500.00`, else `0.00`
4. `discounted_subtotal = subtotal - discount_amount`
5. `tax_amount = round(discounted_subtotal * 0.05)` *(simulated academic tax)*
6. `final_total = discounted_subtotal + tax_amount`

## Order Status Lifecycle

- `Pending` → `Preparing` or `Cancelled`
- `Preparing` → `Ready` or `Cancelled`
- `Ready` → `Completed`
- `Completed` and `Cancelled` are **terminal** states (`409 Conflict` on further transitions).

## JSON Persistence Mechanism

Menu and order records are stored in `data/menu.json` and `data/orders.json`. Missing files are initialized safely; existing malformed or invalid files are never silently overwritten (returning HTTP `500` safely). Writes use a same-directory temporary file, `flush()`, `os.fsync()`, and `os.replace()`, protected by a path-keyed `threading.RLock`.

## Directory Structure

```text
CanteenFlow/
├── main.py
├── README.md
├── requirements.txt
├── .gitignore
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── models.py
│   ├── storage.py
│   ├── routes/
│   │   ├── __init__.py
│   │   ├── menu.py
│   │   └── orders.py
│   └── services/
│       ├── __init__.py
│       ├── menu_service.py
│       ├── order_service.py
│       └── billing_service.py
├── data/
│   ├── menu.json
│   └── orders.json
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_menu.py
│   ├── test_orders.py
│   ├── test_billing.py
│   └── test_storage.py
├── docs/
│   ├── AI_VERIFICATION_LOG.md
│   ├── DESIGN.md
│   └── REQUIREMENT_TRACEABILITY.md
└── outputs/
    ├── sample_bill.json
    ├── test_results.txt
    └── api_demo.md
```

## Automated Testing

```bash
.venv/bin/python -m pytest -v --tb=short
```

**Recorded Final Test Results (`outputs/test_results.txt`):** `74 passed, 0 failed, 0 skipped` (all tests run against isolated `tmp_path` directories; `data/` files remain untouched).

## Technical Limitations

- **Single-process locking only:** `threading.RLock` does not synchronize across multiple Uvicorn workers (`--workers > 1`) or external processes.
- **No cross-file ACID transactions:** `menu.json` and `orders.json` are updated independently; JSON files are rewritten in full on each mutation.
- **Academic scope:** No authentication, no payment gateway, and simulated tax is not statutory GST.

## AI Assistance Disclosure

AI assistance was used for architecture structuring, implementation guidance and code generation across `src/` and `tests/`, runtime verification, and technical claim auditing as documented in [`docs/AI_VERIFICATION_LOG.md`](file:///Users/tusharpandey/Documents/CanteenFlow/docs/AI_VERIFICATION_LOG.md).
