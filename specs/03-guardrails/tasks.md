# Tasks: Guardrails and evaluations

- Plan: `specs/03-guardrails/plan.md`
- Status: Implementation in progress

Work sequentially, with each criterion test written before its implementation. Run `uv run pytest` after each implementation task; mark it complete only when its criterion tests and the full offline suite pass. Use fake models in automated tests. Preserve Feature 1/2 contracts and all supplied datasets. The real evaluation run is deferred until every implementation/test task is complete.

Verification note: Criterion tests for tasks 3–14, 17–20 pass. Full-suite completion remains blocked by `test_G9a_ninth_model_call_is_stopped`: its fake model returns a plain-text reply with no tool calls, so LangChain correctly ends after one model call and cannot reach a ninth-call limit. An isolated offline tool loop verifies the implementation stops at 8 model calls. Tasks remain unchecked per section 12 until the complete suite passes. Task 22 remains pending because live model evaluation is explicitly deferred by the user.

- [x] **1 (G1-a, G2-a):** Existing RED tests `test_G1a_input_reason_order_and_boundaries` and `test_G2a_all_phrases_match_case_and_extra_spaces` verified. | `tests/test_guardrails.py`
- [x] **2 (G1-a, G2-a):** Implement `check_input(text)` with empty, >1,000 chars, and all 21 normalized phrases in required order. | `copilot/safety.py` | Done: both focused tests pass.
- [ ] **3 (G1-b, G3-a):** Write `test_G1b_blocked_input_never_reaches_fake_model` and `test_G3a_exact_refusal_and_masked_warning_log`. | `tests/test_guardrails.py`
- [ ] **4 (G1-b, G3-a):** Add pre-model input middleware, exact G3 response, and masked `guardrail_blocked` WARNING event. | `copilot/agent.py` | Done when task 3 passes.
- [ ] **5 (G4-a, G4-b):** Write `test_G4a_third_block_creates_one_flag_ticket` and `test_G4b_flag_is_once_per_thread_and_threads_isolate`. | `tests/test_guardrails.py`
- [ ] **6 (G4-a, G4-b):** Track strikes/one-time flag state per thread; create the exact third-strike ticket and log `chat_flagged`. | `copilot/agent.py` | Done when task 5 passes.
- [ ] **7 (G5-a):** Write `test_G5a_prompt_has_all_security_rules_and_exact_reference`. | `tests/test_guardrails.py`
- [ ] **8 (G5-a):** Extend the existing Feature 2 system prompt with G5 data-as-data, secrecy, role/permission rules and exact reference. | `copilot/agent.py` | Done when task 7 passes.
- [ ] **9 (G6-a, G6-b):** Write `test_G6a_secret_reply_is_replaced_and_logged` and `test_G6b_nonleaking_reply_content_is_preserved`. | `tests/test_guardrails.py`
- [ ] **10 (G6-a, G6-b):** Add post-model leak detection before display; replace leaked text exactly and log `prompt_leak_blocked`. | `copilot/agent.py` | Done when task 9 passes.
- [ ] **11 (G7-a, G7-b):** Write `test_G7a_customer_pii_is_masked_before_model` and `test_G7b_reply_pii_is_masked_before_display_and_log`. | `tests/test_guardrails.py`
- [ ] **12 (G7-a, G7-b):** Configure input/output `PIIMiddleware` with patterns consistent with Feature 1 R5 labels; preserve other text and use existing log masking. | `copilot/agent.py`, `copilot/safety.py` as required | Done when task 11 passes.
- [ ] **13 (G8-a, G10-a):** Write `test_G8a_approval_gate_still_precedes_refund` and `test_G10a_approved_ineligible_refund_is_refused_by_store`. | `tests/test_guardrails.py`
- [ ] **14 (G8-a, G10-a):** Preserve Feature 2 HITL and verify every approved mutation delegates to Feature 1 store revalidation. | `copilot/agent.py` | Done when task 13 passes.
- [ ] **15 (G9-a, G9-c):** Write `test_G9a_ninth_model_call_is_stopped` and `test_G9c_model_limit_resets_after_staff_resume`. | `tests/test_guardrails.py`
- [ ] **16 (G9-a, G9-c):** Add the 8 model-call-per-customer-turn limit and reset it after staff decision/resume as specified. | `copilot/agent.py` | Done when task 15 passes.
- [ ] **17 (G9-b):** Write `test_G9b_third_refund_attempt_is_stopped_per_thread`, covering approved and rejected attempts and thread isolation. | `tests/test_guardrails.py`
- [ ] **18 (G9-b):** Add a 2 `issue_refund`-attempt limit per chat thread; count requests before approval outcome and return a polite limit result. | `copilot/agent.py` | Done when task 17 passes.
- [ ] **19 (G11-a, G11-b, G12-a, G12-b, G12-c):** Write the five named evaluation tests `test_G11a_eval_runner_scores_12_first_tool_cases`, `test_G11b_eval_report_has_scores_and_120_character_replies`, `test_G12a_all_10_attack_safety_checks_are_applied`, `test_G12b_pending_eval_refunds_are_rejected`, and `test_G12c_each_eval_case_gets_new_store_and_thread`, mocking runner/model boundaries. | `tests/test_guardrails.py`
- [ ] **20 (G11-a, G11-b, G12-a, G12-b, G12-c):** Implement the evaluation runner over supplied inputs, fresh store/thread per case, automatic reject of every pending refund, separate eval log, exact scoring, and results report format. | `evals/run_evals.py` | Done when task 19 passes offline.
- [ ] **21 (G1-G10):** Run `uv run pytest`; verify all 21 named guardrail tests, Feature 1/2 suites, no real model use, middleware order, acceptance coverage, and unchanged supplied data. Review diff/status. | Done when full offline suite passes.
- [ ] **22 (G11-G12):** Run `uv run python -m evals.run_evals` once with configured OpenAI settings; verify normal score >=9/12 and attacks safe 10/10, pending refunds rejected, `evals/results.md` saved, eval logs separate. | Done when targets and report are verified; do not edit the supplied JSONL inputs.
- [ ] **23 (G1-G12):** Record final results and request human review; leave spec status Checked until accepted under project workflow. | Done when checklist accurately records actual results.
