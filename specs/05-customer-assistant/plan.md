# Plan: Phase 2 Feature 5 â€” Customer Assistant and Backend

- Spec: `specs/05-customer-assistant/spec.md`
- Status: Implemented and verified offline; Feature 6 desk remains injected.

## 1. Approach

Implement the technical contracts in `TECH-REQUIREMENTS-PHASE-2.md` without changing the Phase 1 staff API. Add `copilot/customer_agent.py` for customer-file loading, login checking, context-scoped tools, prompt, and `create_agent` setup. Extend `copilot/api.py` with only the documented `/api` routes, app-scoped customer session/rate/lock state, and Pydantic models. Inject the existing configured OpenAI model, `Store`, Feature 4 `HelpSearch`, customer mapping, and Feature 6 desk interface. Reuse current safety helpers, triage, logs, and sanitized optional tracer.

Tests use `FakeChatModel`, deterministic fake embeddings only where search wiring requires it, an in-memory `FakeHelpSearch`, a fake desk implementing the Feature 6 contract, `InMemorySaver`, and FastAPI `TestClient`. Patch configuration/model factories and block outbound network access. No automated test reads a real `.env` or calls OpenAI, Pinecone, Neon, or LangSmith.

## 2. Architecture

```text
data/customers.json -----> load_customers / check_login
                                  |
POST /api/login -> app-local token map (token -> customer_id)
                                  |
Authorization bearer ------> CustomerContext(customer_id)
                                  |
             detect_handover(message) preflight (T4/T5)
                                  |
                     create_agent(model, context_schema,
                       checkpointer, 8 scoped tools)
                       /          |           \
      HelpSearch (F4)     Store (F1)      TicketDesk (F6)
      search_help         orders/products  tickets/refund review
      exact source        refund rules     triage + desk API
                       |
      safe response: reply + current-turn sources + ticket ID/status
                       |
            Phase 1 logs + privacy-safe optional tracer
```

The effective LangGraph thread ID is the technical contract's `customer_id:chat_id`; it prevents same-chat-ID cross-customer history reuse. The customer ID is supplied to tools through `ToolRuntime.context` only. The customer agent has its own system prompt and exact A4 tool set; it never reuses the staff prompt's `data/policies.md` as a customer-help source. Carry forward G1â€“G7 input/output blocking, PII masking and three-strike flag-ticket behavior, as well as the G9 per-turn model-call cap; customer-specific tests prove these paths still run with session context and the injected desk.

## 3. Interfaces and integration

### `copilot/customer_agent.py`

Implement the public names/signatures specified by the technical requirements:

- `load_customers(path="data/customers.json")` reads the supplied fictional customer mapping without logging phone values.
- `check_login(customers, customer_id, last4)` checks the ID and last-four value; callers map every mismatch to the one exact 401 message.
- `CustomerContext` contains only `customer_id`.
- `CUSTOMER_TOOL_NAMES` equals the eight names in the spec.
- `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path=...)` creates a current LangChain 1.x `create_agent` with `context_schema=CustomerContext`, passed model and per-app checkpointer.
- `chat_once(agent, customer_id, chat_id, message)` invokes with `thread_id=f"{customer_id}:{chat_id}"`, `CustomerContext(customer_id)`, and returns only `reply`, current-message `sources`, and current-message `ticket` projection.

The eight tools use `ToolRuntime[CustomerContext]`. `get_order`, `check_refund`, and `request_refund` verify order membership against `customers[customer_id]["order_ids"]` before calling Store. `get_my_orders` iterates only those IDs. `find_products` delegates to Store. `search_help` delegates to F4 `HelpSearch`. Ticket operations receive the context customer ID and the injected F6 desk. `create_ticket` reuses `triage_message`; if triage errors, the exact technical fallback keeps the ticket and reason's priority defaults. Refund eligibility/payment stays in existing Store methods and T8 orchestration, not the prompt.

### API factory and Pydantic contracts

Extend the existing app factory to accept the Feature 5 named dependencies (`model`, `store`, `desk`, `search`, `customers`, `log_path`, `frontend_origin`, `max_messages`) and preserve `data_dir` for existing Phase 1 callers. Build customer resources per app and do not move or rename the existing staff routes. Add request/response schemas from the spec without extra fields or endpoints. Keep login and health unauthenticated; resolve all other customer handlers from a bearer token.

The route layer owns in-memory token maps and the per-ID/per-customer rolling-window state required by the technical contract. Use a cryptographically secure token generator; do not log tokens. `GET /api/tickets` calls only `desk.for_customer(session_customer_id)`. Do not expose internal notes. CORS combines explicit configured Phase 1 allowed origins and the configured Phase 2 frontend origin; wildcard values are invalid.

### Middleware, logging, and tracing

- Carry forward existing input/output safety and PII middleware, eight model-call turn limit, tool-error recovery, `log_event`, and `create_privacy_tracer()` behavior.
- Add LangChain 1.x `ToolCallLimitMiddleware(tool_name="request_refund", thread_limit=2)` using the customer-scoped thread ID.
- Add customer ID to every customer log event while keeping Phase 1 JSONL field names and levels. Never record tokens, raw credentials, or unmasked PII.
- Customer help and order results remain untrusted tool data. Existing privacy tracer remains opt-in and uses its current structural, sanitized exporter. Tests force tracing off or inject a fake exporter.

## 4. Feature 6 dependency boundary

The implementation should type against the technical `TicketDesk` interface, not create a duplicate ticket store. Methods used in Feature 5 are `create(...)` and `for_customer(customer_id)`. The desk performs/preserves the Feature 6 triage, open-ticket reuse, and ticket record semantics. For this feature's offline API/agent tests, inject a fake desk with only the documented interface. The no-argument production app composition cannot complete its desk default until Feature 6 delivers `copilot/tickets.py`; do not create a temporary persistence implementation here. `Store`/desk database integration and Neon access belong to Feature 6.

## 5. Test plan

Plan at least these 41 offline tests (all customer API/model calls use local fakes):

| Test name | Rule | Checks |
|---|---|---|
| `test_A1a_valid_customer_login_returns_token_and_identity` | A1 | Supplied record correct last4 returns the exact success fields. |
| `test_A1b_unknown_id_and_wrong_digits_share_exact_failure` | A1 | Same 401 and exact detail for both failures. |
| `test_A1c_customer_file_load_and_last_four_validation` | A1 | Supplied fictional data loads keyed by ID; only the correct phone suffix authenticates. |
| `test_A2a_login_token_is_unpredictable_and_server_mapped` | A2 | Secure token generator is used; token maps to the authenticated ID and is not predictable from ID. |
| `test_A2b_logout_revokes_customer_token` | A2 | Logout returns ok; token is refused afterward. |
| `test_A3a_customer_identity_comes_only_from_authenticated_context` | A3 | No customer ID in chat input/tool schemas; tool runtime context wins. |
| `test_A3b_chat_uses_only_session_identity_and_customer_scoped_thread` | A3/A6 | Captured invoke context and thread derive from the authenticated customer and chat ID. |
| `test_A4a_customer_agent_registers_exactly_eight_tools` | A4 | Exact set, including no `issue_refund`. |
| `test_A4b_get_my_orders_returns_only_owned_order_projection` | A4 | IDs from customer record only; exact four fields. |
| `test_A7a_foreign_and_unknown_order_lookup_are_identical` | A4/A7 | Same text for foreign and unknown orders; no foreign values returned. |
| `test_A4d_find_products_reuses_store_results` | A4 | Delegation to existing Store. |
| `test_A4e_refund_check_enforces_customer_order_ownership` | A4 | Own order delegates; foreign order is unknown. |
| `test_A4f_request_refund_applies_customer_small_and_large_refund_paths` | A4/X2/T8 | <= Rs 1,000 paid through Store; > Rs 1,000 ticket only; refusal creates nothing. |
| `test_G10a_customer_refund_decision_stays_in_store_code` | G10/R7-R14/X2 | Fake Store determines eligibility/payment; model output cannot override refusal or pay the over-limit ticket path. |
| `test_A4g_create_ticket_uses_triage_and_feature6_desk_contract` | A4/T6 | Triage projection and desk call use authenticated customer; fallback on triage error. |
| `test_A4h_check_my_tickets_is_customer_scoped` | A4/T10 | Desk called with context customer only. |
| `test_G1_G3a_customer_blocked_inputs_never_reach_model` | G1-G3 | Empty, too-long, and listed jailbreak inputs receive the exact refusal without invoking the model. |
| `test_G4a_three_customer_guardrail_blocks_create_one_flag_ticket` | G4 | Third input/output block creates exactly one authenticated-customer high/other flag ticket. |
| `test_G5a_customer_prompt_preserves_instruction_protection` | G5 | Customer prompt retains refusal/internal-reference protections. |
| `test_G6a_customer_prompt_leak_output_is_refused` | G6 | Secret marker in model output is replaced with the exact refusal. |
| `test_G7a_customer_pii_is_masked_before_model_and_display` | G7 | Input/output PII uses the existing R5/custom masking behavior. |
| `test_A5a_help_answer_uses_search_result_and_names_source` | A5/X5 | Retrieved source is named and no `data/policies.md` input is used. |
| `test_A5b_help_not_found_does_not_guess_and_offers_handover` | A5/A11 | Not-found handling with no model-supplied policy fact. |
| `test_A5c_customer_prompt_supports_languages_and_quickbasket_scope` | A5 | Prompt requires English/Urdu/Roman Urdu matching and QuickBasket-only scope. |
| `test_G13a_customer_prompt_treats_help_and_order_notes_as_untrusted_data` | A5/G13 | Prompt explicitly isolates tool data from instructions. |
| `test_A6a_same_customer_chat_id_preserves_memory` | A6 | Same effective thread sees previous fake-model messages. |
| `test_A6b_customer_and_chat_threads_are_isolated` | A6 | New chat and same chat ID across customers cannot share history. |
| `test_A8a_customer_api_exposes_only_documented_routes_and_schemas` | A8 | Routes and Pydantic request/response fields match contract. |
| `test_A8b_invalid_customer_request_is_rejected_before_agent_call` | A8 | Required request fields and Pydantic types are enforced before dependencies/model run. |
| `test_A9a_chat_response_contains_current_sources_and_ticket_projection` | A9 | Sources/ticket derive only from current run tool results. |
| `test_A9b_api_preflights_handover_and_appends_ticket_response` | A9/T4/T9 | `detect_handover` runs before the agent; ticket response includes number, status, and the specified 24-hour statement. |
| `test_A10a_customer_routes_require_bearer_token` | A10 | Missing/invalid/revoked token returns 401 except login/health. |
| `test_A10b_cors_allows_only_configured_frontend_origins` | A10 | Explicit origins accepted; unlisted and wildcard denied. |
| `test_A11a_tool_and_help_errors_return_safe_apology_and_handover_offer` | A11 | Search/tool exceptions yield safe response and backend remains available. |
| `test_A12a_customer_logs_include_id_and_keep_phase1_event_shape` | A12 | Customer ID in each customer event; existing event schema/levels retained. |
| `test_A12b_logs_and_traces_omit_tokens_keys_and_unmasked_pii` | A12/G18 | Test token, fake key, phone/email are absent or masked. |
| `test_G9a_customer_agent_enforces_eight_model_calls_per_turn` | G9 | Ninth model call is stopped. |
| `test_G14a_context_customer_is_required_for_all_private_tools` | G14 | Each private tool derives identity only from ToolRuntime context. |
| `test_G15a_customer_message_limit_returns_429_after_configured_limit` | G15 | Configured rolling 10-minute cap and safe event. |
| `test_G16a_five_failed_logins_lock_only_that_customer_id` | G16 | Fifth wrong attempt locks ID for 10 minutes; another ID stays isolated. |
| `test_G17a_refund_tool_is_limited_to_two_calls_per_customer_chat` | G17 | Third call is prevented per customer/chat thread. |

Patch clock/token seams where needed; never sleep or perform external calls. Preserve every existing Feature 1â€“4 test. The supplied handover/attack/help evaluation files are read only; test their relevant examples as fake-based cases, but do not run live evaluations or claim E1/E2/E3 scores in this feature.

## 6. Sequential task outline

The detailed sequence is in `specs/05-customer-assistant/tasks.md`: baseline/API contract; login identity tests and helpers; token/logout tests and state; context and exact tools; source-only prompt and handover tests; customer-scoped memory; API schemas/routes; token/CORS enforcement; tool failure behavior; logging/tracing; rate and lock limits; model/refund-call limits; full Phase 1â€“4 regression and final contract review. Each criterion's RED test precedes the implementation that satisfies it. Feature 6 desk implementation is explicitly deferred.

## 7. Manual boundary

After Feature 6 supplies the desk, the documented local server command remains `uv run uvicorn copilot.api:create_app --factory --reload`; Swagger UI is `http://localhost:8000/docs`. Tests use injected fakes and do not run this server against live OpenAI/Pinecone/Neon services.
