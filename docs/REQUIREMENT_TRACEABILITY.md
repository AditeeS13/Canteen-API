# Requirement Traceability & Rubric Audit — CanteenFlow API

## 1. Case Study Requirement Traceability

| Req ID | Requirement Description | Source File | Function / Class / Route | Automated Test (`tests/`) | Verification Evidence | Status |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **FR-M1** | Menu CRUD (`item_id`, `name`, `price`, `is_available`) | `src/routes/menu.py`, `src/services/menu_service.py` | `MenuService`, `/menu`, `/menu/{item_id}` | `test_menu.py::test_create_list_get_menu_item`, `test_partial_menu_update`, `test_delete_menu_item_returns_empty_204` | `pytest` passed; live Uvicorn smoke test | Complete |
| **FR-M2** | Reject duplicate IDs, blank names/IDs, invalid prices, nulls, extra fields, ID mutation | `src/models.py`, `src/services/menu_service.py` | `MenuItemCreate`, `MenuItemUpdate`, `Price` | `test_menu.py::test_duplicate_menu_id_returns_409`, `test_invalid_prices_rejected`, `test_menu_item_id_cannot_be_modified` | `pytest` passed (`409`/`422`) | Complete |
| **FR-O1** | Create order with ≥1 items, `StrictInt` qty `1..1000`, duplicate merging, `UUID4`, UTC timestamp | `src/routes/orders.py`, `src/services/order_service.py`, `src/models.py` | `OrderService.create_order`, `OrderCreate`, `Quantity` | `test_orders.py::test_create_single_item_order`, `test_duplicate_item_ids_merge_quantities`, `test_merged_quantity_above_1000_rejected` | `pytest` passed; live Uvicorn smoke test | Complete |
| **FR-O2** | Reject empty orders, unknown items, unavailable items, invalid quantities; no partial orders | `src/services/order_service.py`, `src/models.py` | `OrderService.create_order` | `test_orders.py::test_empty_order_rejected`, `test_unknown_menu_item_in_order_returns_404`, `test_unavailable_menu_item_in_order_returns_409`, `test_failed_order_leaves_register_unchanged` | `pytest` passed (`422`/`404`/`409`) | Complete |
| **FR-O3** | Order-time item & rate snapshots for historical consistency | `src/models.py`, `src/services/order_service.py` | `OrderItemSnapshot`, `Order` | `test_orders.py::test_order_remains_readable_after_menu_item_deletion`, `test_billing.py::test_historical_bill_unchanged_*` | `pytest` passed | Complete |
| **FR-O4** | Lifecycle transitions (`Pending→Preparing→Ready→Completed`; `Cancelled` from `Pending`/`Preparing`; terminal lock) | `src/services/order_service.py` | `ALLOWED_TRANSITIONS`, `OrderService.update_status` | `test_orders.py::test_valid_status_lifecycle_to_completed`, `test_cancellation_from_permitted_states_and_terminal_lock`, `test_invalid_status_transitions_return_409` | `pytest` passed (`200`/`409`) | Complete |
| **FR-B1** | `Decimal` + `ROUND_HALF_UP` billing (`10%` discount `>= 500`, `5%` simulated tax, itemised bill) | `src/services/billing_service.py`, `src/models.py` | `quantize_money`, `generate_bill`, `BillResponse` | `test_billing.py::test_billing_cases_exact_decimal`, `test_round_half_up_behaviour` | `pytest` passed; `outputs/sample_bill.json` | Complete |
| **FR-P1** | Separate JSON files, safe init, non-destructive malformed JSON handling, atomic `os.replace`, `RLock`, safe `500` | `src/storage.py`, `main.py` | `JsonCollectionStore`, `storage_error_handler` | `test_storage.py::test_invalid_existing_json_rejected_without_overwriting`, `test_failed_os_replace_preserves_original_and_cleans_temp`, `test_storage_exception_returns_safe_http_500` | `pytest` passed | Complete |
| **FR-P2** | Restart persistence & single-process concurrency | `src/storage.py`, `main.py` | `create_app`, `JsonCollectionStore._get_lock` | `test_storage.py::test_orders_persist_across_independent_app_instances`, `test_concurrent_order_creation_single_process` | `pytest` passed; live Uvicorn stop/restart | Complete |
| **NFR-1** | AI claim verification (8 claims + disclosure) | `docs/AI_VERIFICATION_LOG.md` | Verification table & explanations | Official docs + `.venv` inspection | `docs/AI_VERIFICATION_LOG.md` | Complete *(Claim 6 `Unsupported`)* |
| **NFR-2** | Documentation, demo guide, and packaging | `README.md`, `docs/DESIGN.md`, `outputs/*` | Docs & ZIP archive | Final QA & extracted ZIP test run | `outputs/test_results.txt`, `outputs/api_demo.md` | Complete |

---

## 2. Academic Assessment Rubric Mapping (Reference Only)

*Note: Marks below reflect the case study's published rubric weights; actual grading is solely at the faculty's discretion.*

| Rubric Criterion | Weight | Mapped Project Evidence | Notes / Caveats |
| :--- | :---: | :--- | :--- |
| Requirements analysis | 10 marks | `docs/REQUIREMENT_TRACEABILITY.md`, Phase 1–2 alignment | Covers all functional, billing, persistence, and API rules. |
| Python implementation | 25 marks | `main.py`, `src/config.py`, `src/models.py`, `src/services/*.py` | Strict `Decimal` math, `StrictInt`, `UUID4`, UTC timestamps. |
| OOP, modularity and API design | 15 marks | `src/routes/*.py`, `src/services/*.py`, `create_app`, `docs/DESIGN.md` | Clean layer separation; 11 OpenAPI endpoints; `200/201/204/404/409/422/500`. |
| File integrity | 10 marks | `src/storage.py`, `tests/test_storage.py` | Atomic `os.replace`, `fsync`, `RLock`; single-process scope disclosed. |
| Testing | 15 marks | `tests/*.py`, `outputs/test_results.txt` | `74 passed` in isolated `tmp_path` runs; `data/` untouched. |
| AI verification | 15 marks | `docs/AI_VERIFICATION_LOG.md` | All 8 claims audited against primary sources; AI usage disclosed. |
| Documentation and viva | 10 marks | `README.md`, `docs/DESIGN.md`, `outputs/api_demo.md`, `outputs/sample_bill.json` | Live Uvicorn demo & student viva readiness depend on student delivery. |
