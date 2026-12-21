# Plan: Store tools and privacy

- Spec: `specs/01-store-tools/spec.md`
- Status: Implemented and verified; ready for manual review

## 1. Approach
Implement Feature 1 as plain Python data and privacy operations, with no model call. Write failing tests for each checked criterion before adding the corresponding implementation. Load the supplied JSON read-only, enrich order item lines from the product catalog, and keep refunds and tickets on each `Store` instance. Use the configured store date for refund boundary checks, with explicit `today` values in boundary tests. Keep the public API and result shapes exactly as TECH-REQUIREMENTS.md section 4 specifies.

## 2. Files
| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | new | `mask_pii(text)` for R5 and delivery-note privacy; `check_input` is reserved for Feature 3. |
| `copilot/store.py` | new | `normalize_order_id`, `Store`, order/product lookup, refund decisions and issue, ticket creation, state listing. |
| `tests/test_store.py` | new | Offline, criterion-named tests for all R1–R18; at least 18 store tests as required. |
| `data/orders.json`, `data/products.json` | unchanged | Supplied fictional source data. |
| `copilot/config.py` | unchanged | Existing `store_today()` supplies the default store date. |

## 3. Data
The store reads the existing order and product lists. For example, `QB-1001` has an `F-102` line of quantity 2 at Rs 260, and the product catalog supplies its name and `fresh` category. The returned line adds `line_total: 520`. The order phone is returned as `0300-*****67`; the raw data remains unchanged.

Each `Store` instance owns empty ticket and refund collections initially. Accepted records follow the section 4 shapes, for example:

```text
ticket: {ticket_id: "T-0001", summary: "...", category: "refund", priority: "normal", order_id: "QB-1001"}
refund: {refund_id: "RF-0001", order_id: "QB-1001", sku: "F-102", reason: "damaged", amount: 520}
```

No module-level mutable state holds orders, tickets, refunds, or ID counters. The source files are not edited.

## 4. Functions
| Function | Inputs | Output | Rules |
|---|---|---|---|
| `mask_pii(text)` | text | text with only the R5 matches replaced by `[PHONE]`, `[CNIC]`, `[EMAIL]`, `[CARD]` | R5, R4 |
| `normalize_order_id(text)` | text | canonical `QB-1001` shape or `None` | R1 |
| `Store(data_dir="data", today=None)` | data folder and optional date text; `None` uses `store_today()` | independent store with loaded data and empty mutable records | R18, R11 |
| `store.get_order(order_id)` | order ID in any form | exact section 4 order dict or `None`; mask phone and note, enrich items | R1–R4 |
| `store.find_products(query)` | search text | at most five section 4 product dicts | R6 |
| `store.check_refund(order_id, sku, reason)` | order, SKU, reason | `{"eligible": bool, "amount": int, "message": str}`; amount 0 if refused | R7–R13 |
| `store.issue_refund(order_id, sku, reason)` | order, SKU, reason | success with refund ID and amount, or failure with `error` | R7–R14 |
| `store.create_ticket(summary, category, priority, order_id=None)` | ticket fields | success with ticket ID, or failure with `error` | R15–R17 |
| `store.list_tickets()` | none | list of exact section 4 ticket dicts | R15–R18 |
| `store.list_refunds()` | none | list of exact section 4 refund dicts | R13, R14, R18 |

Refund checking shares one plain-Python eligibility path used again by `issue_refund`; the issue operation alone adds a record and advances its per-store ID after success. Ticket creation likewise advances its ID only after validation and success. No model is created in either module.

## 5. Screens
None in Feature 1. Staff chat and model-facing tools are Feature 2. Staff approval is added around `issue_refund` in that later agent layer; the store method still independently enforces money rules.

## 6. Test plan
Every row is a future test in `tests/test_store.py`. Parameterized rows check every listed form or matrix cell, while retaining one test name per criterion.

| Test name | Criterion | Rules |
|---|---|---|
| `test_R1a_normalizes_documented_forms` | R1-a | R1 |
| `test_R1b_rejects_other_order_id_shapes` | R1-b | R1 |
| `test_R2a_returns_complete_enriched_order` | R2-a | R2 |
| `test_R2b_unknown_order_returns_none` | R2-b | R2 |
| `test_R3a_masks_order_phone` | R3-a | R3 |
| `test_R4a_masks_personal_data_in_notes` | R4-a | R4, R5 |
| `test_R4b_instruction_like_note_is_data` | R4-b | R4 |
| `test_R5a_masks_all_phone_formats` | R5-a | R5 |
| `test_R5b_masks_cnic_email_and_card_formats` | R5-b | R5 |
| `test_R5c_preserves_other_text` | R5-c | R5 |
| `test_R6a_searches_name_and_sku_case_insensitively` | R6-a | R6 |
| `test_R6b_empty_search_and_five_result_limit` | R6-b | R6 |
| `test_R7a_only_delivered_orders_qualify` | R7-a | R7 |
| `test_R8a_sku_must_belong_to_order_case_insensitively` | R8-a | R8 |
| `test_R9a_normalizes_allowed_reason_spelling` | R9-a | R9 |
| `test_R9b_rejects_unknown_reason` | R9-b | R9 |
| `test_R10a_all_reason_category_cells` | R10-a | R10 |
| `test_R11a_fresh_day_one_and_day_two` | R11-a | R11 |
| `test_R11b_nonfresh_day_seven_and_day_eight` | R11-b | R11 |
| `test_R12a_refunds_line_total_without_delivery_fee` | R12-a | R12 |
| `test_R13a_refunds_each_item_line_once` | R13-a | R13 |
| `test_R14a_issue_returns_first_refund_and_lists_it` | R14-a | R14 |
| `test_R14b_refused_issue_does_not_consume_id` | R14-b | R14 |
| `test_R14c_issue_rechecks_eligibility` | R14-c | R14, R7–R13 |
| `test_R15a_accepts_summary_boundaries_and_optional_order` | R15-a | R15 |
| `test_R15b_rejects_invalid_summary_or_order` | R15-b | R15 |
| `test_R16a_accepts_only_named_categories_and_priorities` | R16-a | R16 |
| `test_R17a_ticket_ids_advance_only_on_success` | R17-a | R17 |
| `test_R18a_stores_start_empty` | R18-a | R18 |
| `test_R18b_stores_do_not_share_state_or_ids` | R18-b | R18 |

## 7. Risks
- Regex replacement order could mistake a phone or CNIC for a card number, or change unrelated text. R5-a to R5-c cover the named formats and preservation.
- Date arithmetic or a wrong category lookup could shift the fresh/day-7 boundary. R10-a and R11-a/b cover the table and both sides of each limit.
- Issuing based on an earlier check could permit a duplicate or stale refund. R13-a and R14-c verify the repeated decision at issue time.
- A module-level collection or premature ID increment could mix stores or skip IDs. R14-b, R17-a and R18-a/b cover those state boundaries.
