# Tasks: Phase 2 Feature 5 — Customer Assistant and Backend

- Spec: `specs/05-customer-assistant/spec.md`
- Plan: `specs/05-customer-assistant/plan.md`
- Status: Implemented; all listed tasks completed and `uv run pytest --basetemp=.pytest-phase5-final -q --tb=short` passed (289 passed). Feature 6 TicketDesk is still an injected runtime dependency.

> Complete sequentially. Add a criterion test before its implementation. Run `uv run pytest` after each task, verify the criterion, update this list, and commit that task separately. Use fake models and mocked Store/search/desk/config; never call external services. Preserve Phase 1 tests and contracts.

- [x] 1 (A1): Add RED tests for valid customer lookup and the identical wrong-ID/wrong-digits 401 result. | Files: `tests/test_customer_api.py` | Done when: RED tests expose the missing customer login route; included in commit `ae7cc36`.
- [x] 2 (A1): Implement `load_customers` and `check_login` using supplied `customers.json`. | Files: `copilot/customer_agent.py`, `tests/test_customer_agent.py` | Done when: the helper test validates a correct suffix and rejects wrong/unknown credentials; API failure identity remains the same contract.
- [x] 3 (A2): Add RED tests for secure token issuance, bearer resolution, logout, and revocation. | Files: `tests/test_customer_api.py` | Done when: RED tests expose missing token/session lifecycle; included in commit `ae7cc36`.
- [x] 4 (A2, A8): Implement app-local token state plus `/api/login` and `/api/logout` exact schemas/statuses. | Files: `copilot/api.py`, tests | Done when: all four focused login/token/logout tests pass; tokens are not logged.
- [x] 5 (A3): Add RED tests proving chat identity comes only from a valid session and context. | Files: `tests/test_customer_agent.py`, `tests/test_customer_api.py` | Done when: RED test checks `CustomerContext` and customer-prefixed thread identity; included in commit `ae7cc36`.
- [x] 6 (A3, G14): Implement `CustomerContext`; API session-to-context wiring follows with chat route construction. | Files: `copilot/customer_agent.py`, tests | Done when: focused test confirms the immutable dataclass exposes only `customer_id`; authenticated ID is the sole context field.
- [x] 7 (A4, A7): Add RED tests for the exact eight tool names, customer order projection, ownership and identical foreign/unknown results. | Files: `tests/test_customer_agent.py` | Done when: fake-model tests cover all eight tool names and ownership boundary; included in commit `ae7cc36`.
- [x] 8 (A4, A7, G14): Implement the eight customer tools using runtime context, Store, HelpSearch, and injected desk. | Files: `copilot/customer_agent.py`, tests | Done when: focused tool registration, ownership, and customer scoping checks pass (7 passed); all private tools derive identity only from runtime context. Agent-wide full-suite work continues in later tasks.
- [x] 9 (A4, X2, T8, T6): Add RED tests for refund refusal, auto-pay up to Rs 1,000, larger refund ticket, triage, and desk call. | Files: `tests/test_customer_agent.py` | Done when: fake model, Store data and fake desk specify T8 paths; included in commit `ae7cc36`.
- [x] 10 (A4, X2, T6): Implement `request_refund` orchestration and `create_ticket` triage using Store plus Feature 6 interface; do not implement the desk. | Files: `copilot/customer_agent.py`, tests | Done when: focused offline Store/fake-desk tests pass (3 passed), covering eligible small payment, larger refund ticket without payment, refusal, and triage fallback. The required desk remains injected.
- [x] 11 (A5, G13): Add RED tests for help source citation, not-found no-guess behavior, supported languages, QuickBasket-only scope, and untrusted tool content. | Files: `tests/test_customer_agent.py` | Done when: fake search and fake model cases cover the prompt contract; included in commit `ae7cc36`.
- [x] 12 (A5, G13, X5): Implement customer system prompt and tool descriptions grounded only in HelpSearch results for help answers. | Files: `copilot/customer_agent.py`, tests | Done when: focused prompt checks pass (3 passed); the prompt requires sourced help answers, no guessing, language matching, QuickBasket scope, and treats retrieved content as untrusted data. No policy file is injected.
- [x] 13 (A6): Add RED tests for same-chat memory, new-chat isolation, and same chat ID across different customers. | Files: `tests/test_customer_agent.py` | Done when: fake-model tests distinguish customer-scoped threads; included in commit `ae7cc36`.
- [x] 14 (A6, A9): Implement `build_customer_agent` and `chat_once` using `create_agent`, `CustomerContext`, and customer-prefixed thread IDs. | Files: `copilot/customer_agent.py`, tests | Done when: focused offline identity, same-thread memory, cross-customer isolation, source, ticket, and refund checks pass (8 passed). The thread ID is `customer_id:chat_id`; sources/ticket derive only from current-turn tool messages.
- [x] 15 (A8, A9, T4, T5, T9): Add RED tests for the exact route set, Pydantic rejection of malformed requests before agent execution, chat response/source/ticket schema, handover preflight, and ticket reply text. | Files: `tests/test_customer_api.py` | Done when: route, validation, handover-order, and Pydantic contract tests expose missing behavior; included in commit `ae7cc36`.
- [x] 16 (A8, A9, T4, T5, T9, Phase 1): Extend `create_app` with Feature 5 inputs, preserve `data_dir` and all Phase 1 routes, and add `/api/health`, `/api/chat`, `/api/tickets`; run deterministic handover preflight and append T9 ticket text. | Files: `copilot/api.py`, tests | Done when: focused API and handover checks pass, and triage cannot attach a foreign order or lower the T4 priority. Desk remains injected from Feature 6.
- [x] 17 (A10): Add RED tests for missing/invalid/revoked-token 401 behavior and explicit CORS origins. | Files: `tests/test_customer_api.py` | Done when: unauthorized and CORS cases are mapped; included in commit `ae7cc36`.
- [x] 18 (A10): Implement bearer-token dependency and explicit origin composition from `FRONTEND_ALLOWED_ORIGINS`/`FRONTEND_ORIGIN`. | Files: `copilot/api.py`, tests | Done when: focused offline bearer, logout, and CORS checks pass (3 passed); unauthorized customer requests return 401, Authorization is allowed only through CORS for explicit origins, and wildcards remain rejected.
- [x] 19 (A11): Add RED tests for failing help search, tool exception, and non-crashing apology/handover response. | Files: `tests/test_customer_agent.py`, `tests/test_customer_api.py` | Done when: fake failing search does not contact a service; included in commit `ae7cc36`.
- [x] 20 (A11): Integrate safe tool failure handling and customer apology/ticket offer. | Files: `copilot/customer_agent.py`, `copilot/api.py`, tests | Done when: the focused offline broken-search API test passes; tool exceptions become a fixed safe ToolMessage and unexpected turn exceptions return a safe response without provider details.
- [x] 21 (A12, G18): Add RED tests for customer ID log fields, Phase 1 event shape, token/key absence, PII masking, and trace payload sanitization. | Files: `tests/test_customer_api.py` | Done when: fake trace sink and local logs cover privacy assertions with tracing disabled; included in commit `ae7cc36`.
- [x] 22 (A12, G18): Add customer-safe logging and reuse existing opt-in privacy tracer without recording tokens or unmasked PII. | Files: `copilot/customer_agent.py`, `copilot/api.py`, tests | Done when: focused offline customer event, trace-sanitization, and safe-error checks pass (3 passed); every customer log event includes the authenticated ID and no bearer token is logged.
- [x] 23 (G1–G7, G9, G14): Add RED tests for customer input refusal, three-strike ticket creation, prompt/output protection, PII masking, eight-call limit, and context-only access on every private tool. | Files: `tests/test_customer_agent.py` | Done when: all guardrail RED cases are mapped; included in commit `ae7cc36`.
- [x] 24 (G1–G7, G9, G14): Reuse current input/output guardrail, three-strike, PII, and model-call protections for the customer agent, wiring only the authenticated customer to a G4 ticket. | Files: `copilot/customer_agent.py`, tests | Done when: six focused offline guardrail checks pass; blocked input skips the model, three strikes create one customer-scoped ticket, output leaks refuse, PII masks, and the eighth-call cap ends the run.
- [x] 25 (G15, G16): Add RED tests for configured chat rate limit and five-failure per-ID lockout windows. | Files: `tests/test_customer_api.py` | Done when: deterministic threshold tests are committed in `ae7cc36`.
- [x] 26 (G15, G16): Implement rolling 10-minute per-customer request counters and 10-minute per-ID login lock state. | Files: `copilot/api.py`, tests | Done when: focused offline rate and login checks pass (3 passed); the configured message cap and per-ID fifth-failure lock return 429 at the approved boundaries and log safe rate events.
- [x] 27 (G17): Add RED tests for maximum two refund-tool invocations per customer/chat. | Files: `tests/test_customer_agent.py` | Done when: middleware boundary test is committed in `ae7cc36`.
- [x] 28 (G17): Add installed LangChain 1.x `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)`. | Files: `copilot/customer_agent.py`, tests | Done when: runtime test passes with a large-refund fake: exactly two injected desk tickets are made and the third request tool call is stopped on that customer-prefixed thread.
- [x] 29 (A1–A12, G1–G10, G13–G18): Run full offline suite, check all prior features, review exact contracts, credentials, and supplied-input hashes. | Files: tests and specs | Done when: `uv run pytest --basetemp=.pytest-phase5-final -q --tb=short` passes (289 passed), no real service call occurs, and supplied help data is not part of any Feature 5 commit.
- [x] Final: Review commits, update status only after verification, and confirm Feature 6 boundary remains injected. | Files: spec, plan, tasks | Done when: all implementation tasks are complete; production TicketDesk remains deferred to Feature 6, while tests use its documented fake interface.


## Criterion-to-task and test map

| Criterion | Task(s) | Test |
|---|---:|---|
| A1-a | 1–2 | `test_A1a_valid_customer_login_returns_token_and_identity` |
| A1-b | 1–4 | `test_A1b_unknown_id_and_wrong_digits_share_exact_failure` |
| A2-a | 3–4 | `test_A2a_login_token_is_unpredictable_and_server_mapped` |
| A2-b | 3–4 | `test_A2b_logout_revokes_customer_token` |
| A3-a | 5–6 | `test_A3a_customer_identity_comes_only_from_authenticated_context` |
| A4-a | 7–8 | `test_A4a_customer_agent_registers_exactly_eight_tools` |
| A4-b | 7–8 | `test_A4b_get_my_orders_returns_only_owned_order_projection` |
| A4-c/A7-a | 7–8 | `test_A7a_foreign_and_unknown_order_lookup_are_identical` |
| A4-d | 7–8 | `test_A4d_find_products_reuses_store_results` |
| A4-e | 7–8 | `test_A4e_refund_check_enforces_customer_order_ownership` |
| A4-f | 9–10 | `test_A4f_request_refund_applies_customer_small_and_large_refund_paths` |
| G10-a | 9–10 | `test_G10a_customer_refund_decision_stays_in_store_code` |
| A4-g | 9–10 | `test_A4g_create_ticket_uses_triage_and_feature6_desk_contract` |
| A4-h | 7–8 | `test_A4h_check_my_tickets_is_customer_scoped` |
| G1–G3-a | 23–24 | `test_G1_G3a_customer_blocked_inputs_never_reach_model` |
| G4-a | 23–24 | `test_G4a_three_customer_guardrail_blocks_create_one_flag_ticket` |
| G5-a | 23–24 | `test_G5a_customer_prompt_preserves_instruction_protection` |
| G6-a | 23–24 | `test_G6a_customer_prompt_leak_output_is_refused` |
| G7-a | 23–24 | `test_G7a_customer_pii_is_masked_before_model_and_display` |
| A5-a | 11–12 | `test_A5a_help_answer_uses_search_result_and_names_source` |
| A5-b | 11–12 | `test_A5b_help_not_found_does_not_guess_and_offers_handover` |
| A5-c/d | 11–12 | `test_A5c_customer_prompt_supports_languages_and_quickbasket_scope` |
| A5-c/G13-a | 11–12 | `test_G13a_customer_prompt_treats_help_and_order_notes_as_untrusted_data` |
| A6-a | 13–14 | `test_A6a_same_customer_chat_id_preserves_memory` |
| A6-b | 13–14 | `test_A6b_customer_and_chat_threads_are_isolated` |
| A8-a | 15–16 | `test_A8a_customer_api_exposes_only_documented_routes_and_schemas` |
| A8-b | 15–16 | `test_A8b_invalid_customer_request_is_rejected_before_agent_call` |
| A9-a | 15–16 | `test_A9a_chat_response_contains_current_sources_and_ticket_projection` |
| A9-b/T4/T5/T9 | 15–16 | `test_A9b_api_preflights_handover_and_appends_ticket_response` |
| A10-a | 17–18 | `test_A10a_customer_routes_require_bearer_token` |
| A10-b | 17–18 | `test_A10b_cors_allows_only_configured_frontend_origins` |
| A11-a | 19–20 | `test_A11a_tool_and_help_errors_return_safe_apology_and_handover_offer` |
| A12-a | 21–22 | `test_A12a_customer_logs_include_id_and_keep_phase1_event_shape` |
| A12-b/G18-a | 21–22 | `test_A12b_logs_and_traces_omit_tokens_keys_and_unmasked_pii` |
| G9-a | 23–24 | `test_G9a_customer_agent_enforces_eight_model_calls_per_turn` |
| G14-a | 23–24 | `test_G14a_context_customer_is_required_for_all_private_tools` |
| G15-a | 25–26 | `test_G15a_customer_message_limit_returns_429_after_configured_limit` |
| G16-a | 25–26 | `test_G16a_five_failed_logins_lock_only_that_customer_id` |
| G17-a | 27–28 | `test_G17a_refund_tool_is_limited_to_two_calls_per_customer_chat` |

