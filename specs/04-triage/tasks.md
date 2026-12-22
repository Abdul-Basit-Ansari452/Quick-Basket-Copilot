# Tasks: Ticket triage

- Spec: `specs/04-triage/spec.md`
- Plan: `specs/04-triage/plan.md`
- Status: Implementation complete; offline suite passed. Live triage evaluation remains pending authorization.

Follow SDD/TDD in order. For each implementation task, first add its named failing acceptance test, then implement only that criterion. Run the focused test and `uv run pytest`; preserve Feature 1–3 behavior and supplied data. Use `tests/fakes.py`; never call a real model during tests.

## Sequential tasks

- [x] **1 (R19-c):** Add `test_R19c_schema_rejects_undocumented_classification_values`; implement `TicketTriage` with exactly the six contract fields and allowed category, priority, and language values. | `tests/test_triage.py`, `copilot/triage.py` | Done: 3 invalid-value cases pass.
- [x] **2 (R19-a, R19-d):** Use the structured-result and one-call tests; implement `triage_message(text, model)` using `with_structured_output(TicketTriage)` and post-processing. | `tests/test_triage.py`, `copilot/triage.py` | Done: structured result, one model call, and G7 input masking pass.
- [x] **3 (R20-a, R20-b):** Use the message-recovery, canonical/none, and canonical-retention tests; implement message order-ID recovery and canonical/none validation. | `tests/test_triage.py`, `copilot/triage.py` | Done: all 8 focused R20 cases pass.
- [x] **4 (R21-a, R21-b):** Use `test_R21a_safety_terms_force_urgent_human` and `test_R21b_safety_substrings_do_not_trigger`; implement case-insensitive whole-word safety checks and required override. | `tests/test_triage.py`, `copilot/triage.py` | Done: all 20 focused R21 cases pass.
- [x] **5 (R22-a, R22-b):** Use `test_R22a_legal_public_terms_force_high_human` and `test_R22b_urgent_priority_is_preserved`; implement the documented high floor, human flag, and urgent preservation. | `tests/test_triage.py`, `copilot/triage.py` | Done: all 10 focused R22 cases pass.
- [x] **6 (R23-a):** Use `test_R23a_summary_is_single_line_and_at_most_120_chars` and the exact-boundary case; implement one-line normalization and maximum length. | `tests/test_triage.py`, `copilot/triage.py` | Done: both focused R23 cases pass.
- [x] **7 (R19-b, G7-a):** Use `test_R19b_cli_triage_prints_structured_result`; implement the separate CLI command using `get_model()` and the existing structured triage function, with masked output. | `tests/test_triage.py`, `copilot/cli.py` | Done: focused CLI test passes; no store or ticket creation.
- [x] **8 (R19–R23, G7-a):** Run `uv run pytest`; verify all mapped criteria, at least six named triage tests, no live model calls, no supplied data changes, and unchanged Feature 1–3 behavior. Review all diffs and record results. | All triage files | Done: 183 passed, including 47 triage cases; live model evaluation was not run.

## Coverage checklist

| Rule | Acceptance criteria | Named tests | Tasks |
|---|---|---|---|
| R19 | R19-a, R19-b, R19-c, R19-d | `test_R19a_returns_exact_structured_fields_and_allowed_values`; `test_R19b_cli_triage_prints_structured_result`; `test_R19c_schema_rejects_undocumented_classification_values`; `test_R19d_structured_model_is_called_once_with_triage_schema` | 1, 2, 7 |
| R20 | R20-a, R20-b | `test_R20a_message_order_id_fills_model_miss`; `test_R20b_output_order_id_is_canonical_or_none`; `test_R20b_canonical_model_order_id_is_preserved` | 3 |
| R21 | R21-a, R21-b | `test_R21a_safety_terms_force_urgent_human`; `test_R21b_safety_substrings_do_not_trigger` | 4 |
| R22 | R22-a, R22-b | `test_R22a_legal_public_terms_force_high_human`; `test_R22b_urgent_priority_is_preserved` | 5 |
| R23 | R23-a | `test_R23a_summary_is_single_line_and_at_most_120_chars` | 6 |
| G7 (inherited) | G7-a | `test_G7a_triage_masks_customer_pii_before_structured_model`; output assertion in R19-b CLI test | 2, 7 |

## Completion record

- Tasks 1–8 complete. `uv run pytest`: 183 passed (136 existing Feature 1–3 tests and 47 triage cases). Supplied datasets unchanged. No automated test calls an external API. Live triage-category evaluation was not run because live evaluations were not authorized in this turn.
