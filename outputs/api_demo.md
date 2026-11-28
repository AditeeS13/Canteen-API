# Faculty Demonstration Guide (3–5 Minutes) — CanteenFlow API

> **Framework vs. Custom Code:** FastAPI supplies routing, OpenAPI/Swagger UI (`/docs`), dependency injection (`Depends`), and automatic `422` validation errors. Pydantic v2 supplies schema parsing and constraints (`max_digits`, `decimal_places`, `StrictInt`, `extra="forbid"`). **Custom project code** implements atomic JSON persistence (`src/storage.py`), duplicate-item merging & status rules (`src/services/order_service.py`), and `Decimal` + `ROUND_HALF_UP` billing (`src/services/billing_service.py`).

---

## 0:00–0:30 — Introduction
- State the problem: campus canteen ordering needs accurate `Decimal` billing, historical price snapshots, and safe local persistence.
- Clarify scope: academic prototype (no real payments, no statutory GST, single-process JSON storage).

## 0:30–1:00 — Architecture & Startup *(Live Step)*
Start the server from `CanteenFlow/`:
```bash
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000
```
Open `http://127.0.0.1:8000/docs` in the browser and hit `GET /health` (`200 OK`: `{"status": "ok"}`).

## 1:00–2:00 — Menu Management *(Live Step)*
1. `GET /menu` → `200 OK` (shows 9 seeded items from `data/menu.json`, including unavailable `M009`).
2. `POST /menu` → `201 Created`:
   ```json
   {"item_id": "M012", "name": "Ginger Chai", "price": "25.00", "is_available": true}
   ```
3. `PATCH /menu/M012` → `200 OK`:
   ```json
   {"price": "30.00"}
   ```

## 2:00–3:00 — Order & Itemised Billing *(Live Step)*
1. `POST /orders` → `201 Created` *(resource created, not payment)*:
   ```json
   {"items": [{"item_id": "M003", "quantity": 2}, {"item_id": "M003", "quantity": 1}]}
   ```
   Point out duplicate `M003` merging (`quantity: 3`), `UUID4` `order_id`, and UTC timestamp.
2. `GET /orders/{order_id}/bill` → `200 OK`:
   - `subtotal`: `"540.00"` (`3 × 180.00`)
   - `discount_amount`: `"54.00"` (`10%` because `>= 500.00`)
   - `discounted_subtotal`: `"486.00"`
   - `tax_amount`: `"24.30"` (`5%` simulated tax)
   - `final_total`: `"510.30"`
   *(Reference previously captured `outputs/sample_bill.json`.)*

## 3:00–3:30 — Validation & Lifecycle Guards *(Live Step)*
1. Unavailable item `POST /orders` with `{"items": [{"item_id": "M009", "quantity": 1}]}` → `409 Conflict`.
2. Invalid quantity `{"items": [{"item_id": "M001", "quantity": 0}]}` → `422 Unprocessable Content`.
3. `PATCH /orders/{order_id}/status` with `{"status": "Preparing"}` → `200 OK`, whereas `{"status": "Completed"}` from `Pending` → `409 Conflict`.

## 3:30–4:15 — Persistence Across Server Restart *(Live Step)*
1. Press `Ctrl+C` to stop Uvicorn.
2. Restart: `.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000`.
3. Call `GET /orders/{order_id}` → `200 OK` (order and `Preparing` status survive restart).

## 4:15–5:00 — Testing & Limitations
- Show `outputs/test_results.txt` (`74 passed` in isolated `tmp_path` storage; `data/` untouched) and `docs/AI_VERIFICATION_LOG.md` (auditing 8 brief claims).
- Summarize JSON limitations: single-process `RLock` only (not multi-worker `--workers > 1`), no cross-file ACID transactions.
