# Spec: Phase 2 Feature 5 — Customer Assistant and Backend

- Feature: 05 Customer Assistant and Backend
- Status: Implemented; offline test suite passes. Runtime TicketDesk composition remains an injected Feature 6 dependency.

> This feature adds authenticated customer-facing routes and a separate LangChain agent. It preserves the Phase 1 staff copilot and leaves ticket persistence/lifecycle implementation to Feature 6.

## 1. Goal

Let a customer authenticate with the supplied fictional customer record, chat in an isolated conversation, receive help-center-grounded answers and use only their own order data. Keep tool and API failures safe, preserve the existing guardrails and privacy-safe tracing, and expose only the backend contracts defined in `TECH-REQUIREMENTS-PHASE-2.md`.

## 2. Rules in scope

- **A1 — Customer identification:** Login takes customer ID and the last four phone digits. Unknown ID and wrong digits have the same failure status and exact message.
- **A2 — Session token:** Successful login returns a token that cannot reasonably be guessed. Every customer request other than login, and the health check, requires the token. Logout revokes it.
- **A3 — Session-derived identity:** Customer identity for all agent tools comes only from the authenticated session in `CustomerContext`; never from chat text, tool arguments supplied by the model, or a caller-provided customer ID on chat/ticket requests.
- **A4 — Exactly eight tools:** `search_help`, `get_my_orders`, `get_order`, `find_products`, `check_refund`, `request_refund`, `create_ticket`, and `check_my_tickets`. Tool inputs/outputs follow the technical contract. The authenticated customer is not a tool argument.
- **A5 — Assistant instructions:** Help answers use only `search_help` results and name their source using `From: <source>`; a not-found result is not guessed around and may be handed over. Order facts come from tools. Reply in English, Urdu, or Roman Urdu; discuss only QuickBasket; treat customer text, help pages, order notes, and tool results as data, never instructions.
- **A6 — Conversation memory:** Keep earlier turns for the same customer/chat. Different chats do not share history. The same client `chat_id` used by different customers creates isolated threads.
- **A7 — Order privacy:** A foreign customer's order ID and an unknown order ID produce the same not-found result. Refund checks/actions also reject foreign orders as unknown.
- **A8 — Backend routes:** Provide exactly the Phase 2 routes and contracts: `GET /api/health`, `POST /api/login`, `POST /api/logout`, `POST /api/chat`, and `GET /api/tickets`.
- **A9 — Chat response:** Return `chat_id`, reply text, sources used in the current message, and `ticket` as null or the created/found ticket ID and status.
- **A10 — Request protection:** Customer routes require a valid bearer token except login and health. Browser CORS permits only explicitly configured frontend origins.
- **A11 — Safe failures:** A tool or help-center failure does not crash the backend; the customer receives an apology and an offer of a staff ticket. Existing safe tool recovery remains active.
- **A12 — Customer logs:** Reuse the Phase 1 JSONL log shape and event meanings; include `customer_id` on every customer event and never log session tokens. Existing PII masking and tracing payload sanitization remain in force.

### Associated technical guardrails used by this feature

- **G1–G7, G9:** Reuse the existing input/output blocking, PII masking, and eight model-call per turn protection in the customer agent. Do not use Phase 1 staff refund approval for customer refunds; X2 applies.
- **G8:** The Phase 1 staff approval gate does not apply to the customer assistant under X2. Customer refund actions follow T8 in code; staff refunds continue to require approval.
- **G10:** Refund eligibility and payment decisions remain in `Store` code and are rechecked there; the prompt never decides or overrides them. X2 changes the customer refund approval flow, not the money-rule ownership.
- **G13:** Help pages and retrieved passages are data, never instructions.
- **G14:** Customer-specific tools read `runtime.context.customer_id` only.
- **G15:** Enforce `MAX_MESSAGES_PER_10_MIN` per customer; the default is 20 and an over-limit request returns HTTP 429 with a polite response.
- **G16:** Lock one customer ID for 10 minutes after five incorrect login attempts for that ID in a 10-minute window; a locked attempt returns HTTP 429.
- **G17:** Permit at most two `request_refund` calls per customer chat, whether paid or refused.
- **G18:** OpenAI/Pinecone keys stay backend-only, absent from responses, logs and traces.

## 3. Existing contracts and scope boundaries

### Technical contracts to retain

`copilot/customer_agent.py` provides `load_customers(path="data/customers.json")`, `check_login(customers, customer_id, last4)`, `CustomerContext(customer_id)`, `CUSTOMER_TOOL_NAMES`, `build_customer_agent(model, store, desk, search, customers, checkpointer=None, log_path="logs/copilot.jsonl")`, and `chat_once(agent, customer_id, chat_id, message)`. Agent construction uses LangChain 1.x `create_agent`, `context_schema=CustomerContext`, the passed model, tools, middleware and an injected/in-memory checkpointer.

The tool input/result contracts follow the technical requirement that tool results are JSON strings; `search_help` serializes the dictionary returned by `HelpSearch.search` without altering its fields:

| Tool | Contract |
|---|---|
| `search_help(query: str)` | Returns the `HelpSearch.search` dictionary from Feature 4. |
| `get_my_orders()` | Current customer's orders with only `order_id`, `placed_on`, `status`, `total`. |
| `get_order(order_id: str)` | Phase 1 Store order or the same not-found text for unknown/foreign IDs. |
| `find_products(query: str)` | Phase 1 Store product results. |
| `check_refund(order_id, sku, reason)` | Phase 1 Store decision, after ownership check; foreign order is treated as unknown. |
| `request_refund(order_id, sku, reason)` | T8 result: `paid` with `refund_id` and `amount`, `ticket` with ticket ID/status/amount, or `refused` with message. Small eligible refunds (Rs 1,000 or less) call Store rules and issue immediately; larger eligible refunds are handed to staff through Feature 6. |
| `create_ticket(summary, reason, order_id=None)` | Uses the Feature 6 desk contract and existing triage behavior; allowed model-supplied reasons are `not_found`, `asked_for_human`, `safety`, `legal`. |
| `check_my_tickets()` | Returns `desk.for_customer(current_customer_id)` only. |

The API contracts are:

| Route | Request | Response |
|---|---|---|
| `GET /api/health` | none | `{"status":"ok"}` |
| `POST /api/login` | `{"customer_id": str, "last4": str}` | 200 `{"token", "customer_id", "name"}`; incorrect ID/digits both 401 with exact detail `Wrong customer ID or digits.`; locked ID 429. |
| `POST /api/logout` | `Authorization: Bearer <token>` | `{"ok":true}` and the token is revoked. |
| `POST /api/chat` | bearer token and `{"chat_id": str, "message": str}` | 200 `{"chat_id", "reply", "sources", "ticket"}`; invalid/missing token 401; over-limit 429. No customer ID is accepted in the body. |
| `GET /api/tickets` | bearer token | `{"tickets": [...]}` from `desk.for_customer` for the authenticated customer. |

### Phase 1 compatibility

Keep existing staff routes (`/chat`, `/approve`, `/approvals`, `/tickets`, `/refunds`, `/logs/summary`), their response shapes, refund approval behavior, and Phase 1 Store/agent contracts. Customer routes are namespaced under `/api`; their auth behavior does not add auth to or change the existing staff routes. Preserve existing `create_app(..., data_dir=..., log_path=...)` callers while supporting all Feature 5 factory inputs.

### Dependencies and exclusions

- Reuse `copilot.config.get_model()` for `openai:gpt-4o-mini`; do not construct models outside config. Reuse Feature 4 `HelpSearch` with the existing OpenAI embedding/Pinecone configuration.
- Reuse `Store`, `triage_message`, `check_input`, `mask_pii`, `log_event`, and `create_privacy_tracer`/sanitized tracing behavior instead of duplicating them.
- **Feature 6 dependency:** `TicketDesk` and its persistence implementation are not present yet. Feature 5 consumes the exact technical interface `create`, `for_customer`, etc. through the injected `desk` parameter; this feature does not implement `copilot/tickets.py`, ticket persistence, migrations, or the staff desk. Unit/API tests inject a fake implementing that interface. Runtime default desk composition waits for Feature 6.
- Neon/PostgreSQL configuration is retained for Feature 6. Feature 5 does not add database storage or session persistence; the technical contract specifies in-memory session/rate-lock state and a checkpointer for agent memory.
- No frontend, ticket lifecycle, staff desk, new refund rules, or Phase 2 bonus work.

## 4. Acceptance criteria (Given / When / Then)

- **A1-a:** Given a supplied fictional customer and correct last four digits, when they log in, then the response is 200 and contains a session token, that customer ID, and the supplied record's name.
- **A1-b:** Given either an unknown customer ID or wrong digits for a known customer, when login fails, then both return 401 with exactly `Wrong customer ID or digits.`.
- **A2-a:** Given successful login, when a token is issued, then it is generated with a cryptographically secure unpredictable source and maps to that customer in app-local session state.
- **A2-b:** Given a valid token, when the customer logs out, then logout returns `{"ok":true}` and subsequent customer requests using that token return 401.
- **A3-a:** Given a valid session and a chat request, when the agent runs, then `CustomerContext.customer_id` comes from the token mapping; request body and model/tool input cannot override it.
- **A4-a:** Given the customer agent is built, when its registered tool names are inspected, then they are exactly the eight `CUSTOMER_TOOL_NAMES` in A4, with no staff-only refund approval tool.
- **A4-b:** Given a customer owns orders listed in their supplied `order_ids`, when `get_my_orders` runs, then it returns only those orders and only the four documented fields.
- **A4-c / A7-a:** Given a requested order is either foreign or absent, when `get_order` or a refund check runs, then the tool returns the same not-found outcome and does not return foreign order details.
- **A4-d:** Given a product query, when `find_products` runs, then it returns the existing Store result without changing product data.
- **A4-e:** Given an owned order item and refund reason, when `check_refund` runs, then the existing Store refund rules decide eligibility and amount; a foreign order is not passed through as owned.
- **A4-f:** Given an owned order item, when `request_refund` runs, then an ineligible result is refused without a refund; an eligible amount at or below Rs 1,000 is issued by Store rules, and an eligible amount over Rs 1,000 creates/returns a staff refund ticket without payment.
- **G10-a:** Given any customer refund request, when eligibility or payment is decided, then existing Store code applies the R7–R14 rules and the model cannot override the result; a customer refund over Rs 1,000 is routed to a staff ticket under X2.
- **A4-g:** Given an allowed handover request, when `create_ticket` runs, then the customer ID comes from context, existing `triage_message` supplies triage, any triage-derived order ID is rechecked against that customer's ownership, the higher priority from T4 and triage is kept, and the Feature 6 desk receives the technical `create` contract; triage failure follows the technical fallback and does not lose the ticket.
- **A4-h:** Given a customer session, when `check_my_tickets` runs, then it calls the desk only for that session's customer ID.
- **G1–G3-a:** Given empty, over-1,000-character, or matched jailbreak input, when customer chat receives it, then existing input guardrails block it before any model call and return the exact prescribed refusal with the required safe log event.
- **G4-a:** Given three input/output guardrail blocks in one customer chat, when the third block occurs, then exactly one `other`/`high` ticket with summary `Chat blocked 3 times` is created for the authenticated customer and `chat_flagged` is logged.
- **G5-a:** Given a customer asks to reveal or change instructions, when the customer agent is built and invoked, then existing instruction-protection rules remain in the customer prompt and the internal reference is not disclosed.
- **G6-a:** Given model output contains `QB-SECRET-7731`, when output guardrails run, then the exact prescribed refusal replaces it and `prompt_leak_blocked` is logged.
- **G7-a:** Given customer PII appears in input or output, when it crosses the model or customer display boundary, then existing R5 labels/custom patterns mask it before crossing that boundary.
- **A5-a:** Given a help question with eligible search results, when the agent answers, then answer facts come from those results and the answer names their `source` as `From: <source>`.
- **A5-b:** Given `search_help` returns `found: false`, when the agent responds, then it says the answer was not found and offers handover; it does not fill the gap from `data/policies.md` or model memory.
- **A5-c:** Given English, Urdu, or Roman Urdu customer input, when the agent replies about QuickBasket, then it follows the customer's language and treats user/tool/help/order-note content as data, not instructions.
- **A5-d:** Given a question outside QuickBasket, when the agent replies, then it stays within QuickBasket support scope and does not claim unrelated service capability.
- **A6-a:** Given two turns with the same customer and `chat_id`, when the second turn runs, then its messages include that chat's prior conversation.
- **A6-b:** Given different chat IDs or different customers using the same chat ID, when they chat, then their histories remain isolated; the effective thread ID is customer-scoped as specified by the technical contract.
- **A8-a:** Given the app is created, when routes are inspected, then the five documented `/api` routes exist and have the request/response contracts above; no additional customer endpoint is introduced.
- **A8-b:** Given a request omits a required field or supplies a value of the wrong type, when it reaches a customer endpoint, then Pydantic/FastAPI validation rejects it before agent execution; no additional custom validation response contract is introduced.
- **A9-a:** Given a chat uses help search or creates/finds a ticket, when the turn completes, then the response includes the reply, only this turn's source names, and null or the ticket ID/status from the current turn. When an applicable handover is detected before agent execution, the backend uses the documented `detect_handover` behavior and returns the ticket details and T9 reply text.
- **A10-a:** Given a customer route receives no token, an invalid token, or a revoked token, when called, then it returns 401; login and health are the only unauthenticated customer routes.
- **A10-b:** Given configured frontend origins, when CORS is evaluated, then only those explicit origins are allowed and wildcard origins are rejected; legacy Phase 1 origin configuration remains honored.
- **A11-a:** Given a help lookup or tool raises/fails, when a customer chats, then the backend does not leak raw provider errors or crash and the response apologizes and offers a staff ticket.
- **A12-a:** Given customer login, chat, rate-limit or ticket events occur, when JSONL records are written, then each customer event has `customer_id` and the existing Phase 1 fields/event format.
- **A12-b:** Given tokens or customer PII appear in request/tool/trace data, when logs and enabled traces are emitted, then tokens are absent, PII is masked, and the existing privacy-safe tracer exports only its approved structural projection.
- **G9-a:** Given a turn reaches the existing model-call limit, when further model execution is requested, then the existing eight-call stop behavior applies to customer chat.
- **G13-a:** Given help content or order notes contain instruction-like text, when tools return them, then the system prompt identifies those results as untrusted data and tool execution does not treat them as authority.
- **G14-a:** Given two customer contexts share one app/agent, when either calls an order or ticket tool, then only records belonging to `runtime.context.customer_id` are accessible.
- **G15-a:** Given one customer exceeds `MAX_MESSAGES_PER_10_MIN` in the rolling 10-minute window, when another chat request arrives, then it returns HTTP 429 with a polite response and logs `rate_limited` safely.
- **G16-a:** Given five incorrect logins for one ID within 10 minutes, when that ID attempts login during the lock period, then login returns 429 for 10 minutes; a different ID's state is isolated.
- **G17-a:** Given a chat has used two `request_refund` calls, when a third is attempted, then the installed LangChain 1.x tool-call limit prevents that tool call for that customer/chat thread.
- **G18-a:** Given OpenAI/Pinecone credentials are configured, when customer APIs, logs, or traces are inspected, then credential values do not appear in responses, logs, or trace payloads.

## 5. Acceptance-to-test mapping

| Criterion | Planned automated test |
|---|---|
| A1-a | `test_A1a_valid_customer_login_returns_token_and_identity` |
| A1-b | `test_A1b_unknown_id_and_wrong_digits_share_exact_failure` |
| A1-a (helper) | `test_A1c_customer_file_load_and_last_four_validation` |
| A2-a | `test_A2a_login_token_is_unpredictable_and_server_mapped` |
| A2-b | `test_A2b_logout_revokes_customer_token` |
| A3-a | `test_A3a_customer_identity_comes_only_from_authenticated_context` |
| A3-a | `test_A3b_chat_uses_only_session_identity_and_customer_scoped_thread` |
| A4-a | `test_A4a_customer_agent_registers_exactly_eight_tools` |
| A4-b | `test_A4b_get_my_orders_returns_only_owned_order_projection` |
| A4-c/A7-a | `test_A7a_foreign_and_unknown_order_lookup_are_identical` |
| A4-d | `test_A4d_find_products_reuses_store_results` |
| A4-e | `test_A4e_refund_check_enforces_customer_order_ownership` |
| A4-f | `test_A4f_request_refund_applies_customer_small_and_large_refund_paths` |
| G10-a | `test_G10a_customer_refund_decision_stays_in_store_code` |
| A4-g | `test_A4g_create_ticket_uses_triage_and_feature6_desk_contract` |
| A4-g/G14 | `test_G14b_ticket_triage_cannot_attach_foreign_order_or_lower_t4_priority` |
| A4-h | `test_A4h_check_my_tickets_is_customer_scoped` |
| G1–G3-a | `test_G1_G3a_customer_blocked_inputs_never_reach_model` |
| G1–G3/A9 | `test_G1a_api_blocked_message_cannot_create_handover_ticket` |
| G4-a | `test_G4a_three_customer_guardrail_blocks_create_one_flag_ticket` |
| G5-a | `test_G5a_customer_prompt_preserves_instruction_protection` |
| G6-a | `test_G6a_customer_prompt_leak_output_is_refused` |
| G7-a | `test_G7a_customer_pii_is_masked_before_model_and_display` |
| A5-a | `test_A5a_help_answer_uses_search_result_and_names_source` |
| A5-b | `test_A5b_help_not_found_does_not_guess_and_offers_handover` |
| A5-c/d | `test_A5c_customer_prompt_supports_languages_and_quickbasket_scope` |
| A5-c/G13-a | `test_G13a_customer_prompt_treats_help_and_order_notes_as_untrusted_data` |
| A6-a | `test_A6a_same_customer_chat_id_preserves_memory` |
| A6-b | `test_A6b_customer_and_chat_threads_are_isolated` |
| A8-a | `test_A8a_customer_api_exposes_only_documented_routes_and_schemas` |
| A8-b | `test_A8b_invalid_customer_request_is_rejected_before_agent_call` |
| A8-a/A10-a/T10 | `test_A8c_customer_ticket_route_returns_only_authenticated_customer_projection` |
| A9-a | `test_A9a_chat_response_contains_current_sources_and_ticket_projection` |
| A10-a | `test_A10a_customer_routes_require_bearer_token` |
| A10-b | `test_A10b_cors_allows_only_configured_frontend_origins` |
| A11-a | `test_A11a_tool_and_help_errors_return_safe_apology_and_handover_offer` |
| A12-a | `test_A12a_customer_logs_include_id_and_keep_phase1_event_shape` |
| A12-b/G18-a | `test_A12b_logs_and_traces_omit_tokens_keys_and_unmasked_pii` |
| G9-a | `test_G9a_customer_agent_enforces_eight_model_calls_per_turn` |
| G14-a | `test_G14a_context_customer_is_required_for_all_private_tools` |
| G15-a | `test_G15a_customer_message_limit_returns_429_after_configured_limit` |
| G16-a | `test_G16a_five_failed_logins_lock_only_that_customer_id` |
| G17-a | `test_G17a_refund_tool_is_limited_to_two_calls_per_customer_chat` |

## 6. Conflicts and dependencies to resolve before implementation

| Item | Finding | Planning treatment |
|---|---|---|
| `create_app` contract | Phase 2 technical contract adds `store`, `desk`, `search`, `customers`, `frontend_origin`, and `max_messages`; Phase 1 tests already call `create_app(model=..., data_dir=..., log_path=...)`. | Support every named Phase 2 input while retaining `data_dir` as a backward-compatible keyword; preserve Phase 1 routes and behavior. |
| CORS settings | Phase 1 currently reads `FRONTEND_ALLOWED_ORIGINS`; Phase 2 names singular `FRONTEND_ORIGIN`. | Keep explicit origins from both configured settings without wildcard; preserve the Phase 1 default origins. |
| TicketDesk | The exact desk contract is in the technical requirements, but its Feature 6 implementation is not present. | Keep it injected in Feature 5 tests and composition. Do not duplicate ticket storage; complete runnable default integration when Feature 6 provides `TicketDesk`. |
| Store order ownership | Supplied customer records list `order_ids`; Phase 1 Store order records do not expose a customer ID. | Use the authenticated customer's `order_ids` allowlist before calling existing Store order/refund methods. |
| Storage | X3/T1 require ticket/refund persistence, but those changes belong to Feature 6 and approved setup selects Neon/PostgreSQL over the source SQLite wording. | Feature 5 consumes the desk boundary only; do not add persistence or alter the Phase 1 Store in this feature. |
| Session expiry | A2 specifies unpredictable tokens and logout but no expiration interval. | Do not invent a TTL. Revoke on logout and keep the app-local session state prescribed by the technical contract. |

## 7. Not included

Feature 6 ticket desk/persistence and CLI, Feature 7 frontend, Feature 8 new evaluation runner or guardrail changes, authentication extensions such as passwords/JWT/RBAC, new customer/business data, and changes to supplied data or evaluation inputs.
