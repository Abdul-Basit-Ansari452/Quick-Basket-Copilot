# Tasks: Store tools and privacy

- Plan: `specs/01-store-tools/plan.md`
- Status: Planned; every task remains unchecked because no tests or application code have been written

Follow each test task with its implementation task. Each task is intended to take 30 minutes or less. Test names and criterion mapping are specified in the plan. Do not edit the supplied data.

- [x] 1 (R5; R5-a/b/c): Write `test_R5a_masks_all_phone_formats`, `test_R5b_masks_cnic_email_and_card_formats`, and `test_R5c_preserves_other_text`. | File: `tests/test_store.py` | Done when all three fail for the missing privacy function.
- [x] 2 (R5; R5-a/b/c): Implement `mask_pii(text)` with the exact labels and text preservation. | File: `copilot/safety.py` | Done when task 1 tests pass.
- [x] 3 (R1; R1-a/b): Write `test_R1a_normalizes_documented_forms` and `test_R1b_rejects_other_order_id_shapes`. | File: `tests/test_store.py` | Done when both fail for the missing normalizer.
- [x] 4 (R1; R1-a/b): Implement `normalize_order_id(text)`. | File: `copilot/store.py` | Done when task 3 tests pass.
- [x] 5 (R18; R18-a/b): Write `test_R18a_stores_start_empty` and `test_R18b_stores_do_not_share_state_or_ids` before store code. | File: `tests/test_store.py` | Done when both fail for missing store behavior.
- [x] 6 (R18; R18-a): Implement `Store(data_dir="data", today=None)`, per-instance empty collections, and empty list methods; use the existing `store_today()` default. | File: `copilot/store.py` | Done when task 5 passes.
- [x] 7 (R2; R2-a/b): Write `test_R2a_returns_complete_enriched_order` and `test_R2b_unknown_order_returns_none`. | File: `tests/test_store.py` | Done when both fail for missing lookup.
- [x] 8 (R2; R2-a/b): Implement `store.get_order` with the exact fields and product-enriched item lines. | File: `copilot/store.py` | Done when task 7 tests pass.
- [x] 9 (R3, R4; R3-a, R4-a/b): Write `test_R3a_masks_order_phone`, `test_R4a_masks_personal_data_in_notes`, and `test_R4b_instruction_like_note_is_data`. | File: `tests/test_store.py` | Done when privacy assertions fail.
- [x] 10 (R3, R4; R3-a, R4-a/b): Mask returned order phones and notes; leave instruction-like note text inert. | File: `copilot/store.py` | Done when task 9 tests pass.
- [ ] 11 (R6; R6-a/b): Write `test_R6a_searches_name_and_sku_case_insensitively` and `test_R6b_empty_search_and_five_result_limit`. | File: `tests/test_store.py` | Done when both fail for missing product search.
- [ ] 12 (R6; R6-a/b): Implement `store.find_products`. | File: `copilot/store.py` | Done when task 11 tests pass.
- [ ] 13 (R7, R8; R7-a, R8-a): Write `test_R7a_only_delivered_orders_qualify` and `test_R8a_sku_must_belong_to_order_case_insensitively`. | File: `tests/test_store.py` | Done when both fail for missing refund check.
- [ ] 14 (R7, R8; R7-a, R8-a): Begin plain-Python `store.check_refund` with delivered-order and SKU-in-order checks. | File: `copilot/store.py` | Done when task 13 tests pass.
- [ ] 15 (R9; R9-a/b): Write `test_R9a_normalizes_allowed_reason_spelling` and `test_R9b_rejects_unknown_reason`. | File: `tests/test_store.py` | Done when reason behavior fails.
- [ ] 16 (R9; R9-a/b): Add the six allowed reasons and documented spelling normalization to `store.check_refund`. | File: `copilot/store.py` | Done when task 15 tests pass.
- [ ] 17 (R10; R10-a): Write `test_R10a_all_reason_category_cells`, parameterized across all 24 outcomes. | File: `tests/test_store.py` | Done when the matrix has failing cases.
- [ ] 18 (R10; R10-a): Enforce the full reason/category matrix in `store.check_refund`. | File: `copilot/store.py` | Done when task 17 passes.
- [ ] 19 (R11; R11-a/b): Write `test_R11a_fresh_day_one_and_day_two` and `test_R11b_nonfresh_day_seven_and_day_eight`. | File: `tests/test_store.py` | Done when boundary behavior fails.
- [ ] 20 (R11; R11-a/b): Add delivery-day-based date limits to `store.check_refund`. | File: `copilot/store.py` | Done when task 19 tests pass.
- [ ] 21 (R12; R12-a): Write `test_R12a_refunds_line_total_without_delivery_fee`. | File: `tests/test_store.py` | Done when the amount assertion fails.
- [ ] 22 (R12; R12-a): Return the selected line's quantity times price, excluding delivery fee. | File: `copilot/store.py` | Done when task 21 passes.
- [ ] 23 (R13, R14; R13-a, R14-a/b/c): Write `test_R13a_refunds_each_item_line_once`, `test_R14a_issue_returns_first_refund_and_lists_it`, `test_R14b_refused_issue_does_not_consume_id`, and `test_R14c_issue_rechecks_eligibility`. | File: `tests/test_store.py` | Done when issue, duplicate and recheck assertions fail.
- [ ] 24 (R13, R14; R13-a, R14-a/b/c): Implement `store.issue_refund` and `store.list_refunds`; recheck all rules before mutation, prevent duplicate line refunds, and advance IDs only on success. | File: `copilot/store.py` | Done when task 23 tests pass.
- [ ] 25 (R15, R16; R15-a/b, R16-a): Write `test_R15a_accepts_summary_boundaries_and_optional_order`, `test_R15b_rejects_invalid_summary_or_order`, and `test_R16a_accepts_only_named_categories_and_priorities`. | File: `tests/test_store.py` | Done when ticket validation assertions fail.
- [ ] 26 (R15, R16, R18; R15-a/b, R16-a, R18-b): Implement `store.create_ticket` validation and `store.list_tickets`; verify completed store isolation. | File: `copilot/store.py` | Done when task 25 and `test_R18b_stores_do_not_share_state_or_ids` pass.
- [ ] 27 (R17; R17-a): Write `test_R17a_ticket_ids_advance_only_on_success`. | File: `tests/test_store.py` | Done when the numbering assertion fails.
- [ ] 28 (R17; R17-a): Number accepted tickets consecutively without consuming an ID on refusal. | File: `copilot/store.py` | Done when task 27 passes.
- [ ] 29 (R1–R18): Run `uv run pytest`, confirm at least 18 store tests and all setup tests pass, and review every public signature and output against TECH-REQUIREMENTS.md section 4. | Files: `tests/test_store.py`, `copilot/store.py`, `copilot/safety.py` | Done when the suite is green and the contract matches.
- [ ] 30 (R1–R18): Record final verification and request review; set the spec to Done only when the feature is accepted and merged under the project workflow. | Files: `specs/01-store-tools/spec.md`, `specs/01-store-tools/tasks.md` | Done when review and status reflect the actual outcome.
