# Tasks: Support agent and logs

- Plan: `specs/02-agent-logs/plan.md`
- Status: Implementation verified; ready for human review

Work in order. Each checkbox is a small test or implementation step intended for 30 minutes or less. Write the named test first, observe its expected failure, implement only enough to pass, run `uv run pytest`, and mark the implementation task complete only when its criterion tests and the full offline suite pass. Preserve supplied data and Feature 1 behavior. Do not start Feature 3.

- [x] **1 (L1-a, L2-a):** Write `test_L1a_appends_jsonl_and_creates_parent` and `test_L2a_chat_event_has_iso_time_level_event_thread`; observe failure for missing log writer. | File: `tests/test_logs.py`
- [x] **2 (L1-a, L2-a):** Implement `log_event` JSONL append, parent creation, ISO time, and required fields. | File: `copilot/logs.py` | Done when task 1 tests pass; full suite remains RED for later tasks.
- [x] **3 (L4-a, L4-b):** Write `test_L4a_masks_nested_pii_before_message_truncation` and `test_L4b_never_logs_api_key`; observe failure. | File: `tests/test_logs.py`
- [x] **4 (L4-a, L4-b):** Apply Feature 1 `mask_pii` recursively; prevent key logging; cap message text at 500 after masking. | File: `copilot/logs.py` | Done when task 3 tests pass; full suite remains RED for later tasks.
- [x] **5 (L7-a, L7-b):** Write `test_L7a_summary_counts_exact_eight_fields` and `test_L7b_missing_file_returns_eight_zeros`; observe failure. | File: `tests/test_logs.py`
- [x] **6 (L7-a, L7-b):** Implement exact `summarize_logs` counting contract. | File: `copilot/logs.py` | Done when task 5 tests pass; full suite remains RED for later tasks.
- [x] **7 (R24-a):** Write `test_R24a_exact_five_tools_delegate_to_same_store` using a fake model and Feature 1 store; observe failure. | File: `tests/test_agent.py`
- [x] **8 (R24-a):** Add `TOOL_NAMES`, the five exact typed tools and store delegation, and a minimal `create_agent` builder with a passed model. | File: `copilot/agent.py` | Done when task 7 test passes; full suite remains RED for later tasks.
- [x] **9 (R25-a, R25-b):** Write `test_R25a_prompt_contains_policies_and_tool_grounding` and `test_R25b_prompt_covers_language_scope_and_ticket`; observe failure. | File: `tests/test_agent.py`
- [x] **10 (R25-a, R25-b):** Load the supplied policies read-only and add the documented tool, refund, language, scope, and ticket instructions. | File: `copilot/agent.py` | Done when task 9 tests pass; full suite remains RED for later tasks.
- [x] **11 (R26-a, R26-b):** Write `test_R26a_same_thread_remembers_prior_turn` and `test_R26b_new_thread_has_no_prior_messages`; observe failure. | File: `tests/test_agent.py`
- [x] **12 (R26-a, R26-b):** Add per-agent default `InMemorySaver` and thread-based memory; keep separate threads isolated. | File: `copilot/agent.py` | Done when task 11 tests pass; full suite remains RED for later tasks.
- [x] **13 (R24-b, L6-a):** Write `test_R24b_refund_waits_for_approval_and_rejection_does_not_pay` and `test_L6a_approval_logs_decision_and_masked_reason`; observe failure. | File: `tests/test_agent.py`
- [x] **14 (R24-b, L6-a):** Add `HumanInTheLoopMiddleware` before refund execution, same-thread resume, and decision logging for approve/reject with reason. Keep Feature 1 eligibility checks authoritative. | Files: `copilot/agent.py`, `copilot/cli.py` as needed | Done when task 13 tests pass; full suite remains RED for later tasks.
- [x] **15 (R28-a, L5-a):** Write `test_R28a_tool_exception_recovers_and_logs_safely` and `test_L5a_tool_logs_masked_args_status_and_duration`; observe failure. | File: `tests/test_agent.py`
- [x] **16 (R28-a, L5-a):** Add tool-call timing/logging and generic tool-error recovery middleware; verify middleware order and no raw exception leak. | File: `copilot/agent.py` | Done when task 15 tests pass; full suite remains RED for later tasks.
- [x] **17 (L3-a, L3-b):** Write `test_L3a_feature_two_event_names_and_levels` and `test_L3b_later_guardrail_events_use_warning_schema`; observe failure. | File: `tests/test_logs.py`
- [x] **18 (L3-a, L3-b):** Wire message and error event logging through the agent/CLI, with correct levels and thread IDs; support later guardrail event schema without implementing their triggers. | Files: `copilot/agent.py`, `copilot/logs.py`, `copilot/cli.py` as needed | Done when task 17 tests pass; full suite remains RED for the CLI tasks.
- [x] **19 (R29-a):** Write `test_R29a_agent_uses_passed_fake_and_cli_uses_config`; observe failure without calling a real model. | File: `tests/test_agent.py`
- [x] **20 (R29-a):** Wire CLI model creation through existing `get_model()` and pass that model into `build_agent`; do not create models elsewhere. | File: `copilot/cli.py` | Done when task 19 test passes; full suite remains RED for later CLI tasks.
- [x] **21 (R27-a, R27-b):** Write `test_R27a_cli_shows_tools_before_final_reply` and `test_R27b_cli_new_and_exit`; observe failure. | File: `tests/test_agent.py`
- [x] **22 (R27-a, R27-b):** Complete terminal chat progress, final-only reply, `new`, `exit`, and approval resume interaction. | File: `copilot/cli.py` | Done when task 21 tests and the extra R24-b CLI rejection test pass; full suite remains RED for the log CLI task.
- [x] **23 (L8-a, L8-b):** Write `test_L8a_cli_logs_displays_summary` and `test_L8b_cli_last_twenty_readable_events`; observe failure. | File: `tests/test_logs.py`
- [x] **24 (L8-a, L8-b):** Add summary and recent-line CLI commands using `summarize_logs`; keep display human-readable. | File: `copilot/cli.py` | Done when task 23 tests and `uv run pytest` pass.
- [x] **25 (R24-R29, L1-L8):** Run `uv run pytest`; verify all 25 named Feature 2 tests, every acceptance criterion, exact public contract, fake-model-only tests, and no data or secret changes. Review `git diff` and `git status`. | Done: 113 passed, 0 failed; coverage and Git review complete.
- [x] **26 (R24-R29, L1-L8):** Record verification in this checklist and request manual review. Set the spec status to Done only under the project's acceptance workflow. | Done: review requested; spec remains Checked pending acceptance.

Verification on 2026-12-22: `uv run pytest` collected 113 tests and passed all 113. All 25 Feature 2 tests and the 88 existing setup/Feature 1 tests pass offline. The 22 acceptance criteria map to named tests in the plan. No supplied data, evaluation cases, templates, or GitHub files changed.
