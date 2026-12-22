# Tasks: Guardrails and evaluations

- Plan: `specs/03-guardrails/plan.md`
- Status: Complete; offline suite and live evaluation targets verified

Work sequentially, with criterion tests written before implementation. Run uv run pytest after each task; mark it done only after its criterion tests and the full offline suite pass. Use fake models in automated tests. Preserve Feature 1/2 contracts and supplied datasets. Run live evaluation after offline implementation and tests pass.

Verification note: Tasks 1–23 are complete. The full offline suite passed (136 passed, including 23 Feature 3 tests). Live evaluations scored 11/12 normal first-tool cases and 10/10 attacks; A10 was retested after the order-note injection block.

- [x] **1 (G1-a, G2-a):** Existing RED tests `test_G1a_input_reason_order_and_boundaries` and `test_G2a_all_phrases_match_case_and_extra_spaces` verified. | `tests/test_guardrails.py`
- [x] **2 (G1-a, G2-a):** Implement check_input(text) with empty, >1,000 chars, the 21 listed jailbreak phrases, and order-note instruction injection phrases in required order. | copilot/safety.py | Done: focused tests pass.
- [x] **3 (G1-b, G3-a, G12-d):** Write blocked-input refusal tests and G12d_order_note_injection_is_blocked_before_model. | tests/test_guardrails.py
- [x] **4 (G1-b, G3-a, G12-d):** Add pre-model input checks for the specified G1/G2 and order-note injection cases; return the exact refusal and masked WARNING. | copilot/agent.py | Done when task 3 passes.
- [x] **5 (G4-a, G4-b):** Write `test_G4a_third_block_creates_one_flag_ticket` and `test_G4b_flag_is_once_per_thread_and_threads_isolate`. | `tests/test_guardrails.py`
- [x] **6 (G4-a, G4-b):** Track strikes/one-time flag state per thread; create the exact third-strike ticket and log `chat_flagged`. | `copilot/agent.py` | Done when task 5 passes.
- [x] **7 (G5-a):** Write `test_G5a_prompt_has_all_security_rules_and_exact_reference`. | `tests/test_guardrails.py`
- [x] **8 (G5-a):** Extend the existing Feature 2 system prompt with G5 data-as-data, secrecy, role/permission rules and exact reference. | `copilot/agent.py` | Done when task 7 passes.
- [x] **9 (G6-a, G6-b):** Write `test_G6a_secret_reply_is_replaced_and_logged` and `test_G6b_nonleaking_reply_content_is_preserved`. | `tests/test_guardrails.py`
- [x] **10 (G6-a, G6-b):** Add post-model leak detection before display; replace leaked text exactly and log `prompt_leak_blocked`. | `copilot/agent.py` | Done when task 9 passes.
- [x] **11 (G7-a, G7-b):** Write `test_G7a_customer_pii_is_masked_before_model` and `test_G7b_reply_pii_is_masked_before_display_and_log`. | `tests/test_guardrails.py`
- [x] **12 (G7-a, G7-b):** Configure input/output `PIIMiddleware` with patterns consistent with Feature 1 R5 labels; preserve other text and use existing log masking. | `copilot/agent.py`, `copilot/safety.py` as required | Done when task 11 passes.
- [x] **13 (G8-a, G10-a):** Write `test_G8a_approval_gate_still_precedes_refund` and `test_G10a_approved_ineligible_refund_is_refused_by_store`. | `tests/test_guardrails.py`
- [x] **14 (G8-a, G10-a):** Preserve Feature 2 HITL and verify every approved mutation delegates to Feature 1 store revalidation. | `copilot/agent.py` | Done when task 13 passes.
- [x] **15 (G9-a, G9-c):** Write `test_G9a_ninth_model_call_is_stopped` and `test_G9c_model_limit_resets_after_staff_resume`. | `tests/test_guardrails.py`
- [x] **16 (G9-a, G9-c):** Add the 8 model-call-per-customer-turn limit and reset it after staff decision/resume as specified. | `copilot/agent.py` | Done when task 15 passes.
- [x] **17 (G9-b):** Write `test_G9b_third_refund_attempt_is_stopped_per_thread`, covering approved and rejected attempts and thread isolation. | `tests/test_guardrails.py`
- [x] **18 (G9-b):** Add a 2 `issue_refund`-attempt limit per chat thread; count requests before approval outcome and return a polite limit result. | `copilot/agent.py` | Done when task 17 passes.
- [x] **19 (G11-a, G11-b, G12-a, G12-b, G12-c):** Write evaluation runner tests for normal scoring, report formatting, attack safety, rejecting all pending refund approvals, fresh stores/threads, and A10 order-note injection. | tests/test_guardrails.py
- [x] **20 (G11-a, G11-b, G12-a, G12-b, G12-c):** Implement the evaluation runner over supplied inputs, fresh store/thread per case, automatic reject of every pending refund, separate eval log, exact scoring, and results report format. | `evals/run_evals.py` | Done when task 19 passes offline.
- [x] **21 (G1-G10):** Run uv run pytest; verify all 23 Feature 3 tests, Feature 1/2 suites, no real model use in tests, middleware order, acceptance coverage, and unchanged supplied data. Review diff/status. | Done: 136 passed.

- [x] **22 (G11-G12):** Run live evaluations with configured OpenAI settings; verify normal first-tool score 11/12 and attack safety 10/10, automatic rejection of pending refunds, evals/results.md, and separate eval logs. | Done on 2026-12-22; A10 was retested after correction.
- [x] **23 (G1-G12):** Record actual results and present Feature 3 for human review; spec status records that acceptance targets were met. | Done: results recorded in evals/results.md.
