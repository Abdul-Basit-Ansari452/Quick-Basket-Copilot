# Tasks: Phase 2 Feature 7 — Customer Web Chat

- Spec: `specs/07-web-chat/spec.md`
- Plan: `specs/07-web-chat/plan.md`
- Status: W1–W8 implementation and offline checks complete; final live acceptance pending Pinecone/Neon target confirmation and rendered-browser review. Not marked Done. Staff dashboard bonus remains gated.

Follow SDD/TDD sequentially. W1–W8 remain mandatory. Use mocked existing FastAPI contracts, preserve privacy and backend authorization, and do not fabricate data. The staff dashboard direction is user-approved but implementation is gated until Features 4–8 are merged per the client brief's Bonus sequencing rule.

## Sequential tasks

- [x] **1 — Contract and baseline review:** Re-read W1–W8, inspect current frontend routes/components and Pydantic responses, confirm API base/CORS, and record the staff dashboard sequencing gate. `specs/07-web-chat/` is canonical; no `specs/07-web-ui/` directory or references were found. No endpoints or response fields were added.
- [x] **2 — Customer RED tests:** Added 20 named mocked cases for W1–W8 and D1–D5 in `frontend/tests/customer-web-ui.red.test.tsx`. Full RED run: 13 new failures and 45 passing tests (38 existing plus 7 new); commit `6ba32e1`. No collection errors or external calls.
- [x] **3 — Design foundation:** Added exact approved CSS variable/Tailwind tokens, accessible semantic colors, Geist/Inter system typography without remote font fetch, a customer-only responsive shell, and restrained visual effects. `npm test -- --run tests/customer-shell.test.tsx` (2 passed), `npm run lint`, and `npm run typecheck` passed. D1, D2, and D4 verified.
- [x] **4 — Customer API client:** Added typed calls and safe errors for `POST /api/login`, `POST /api/logout`, `POST /api/chat`, and `GET /api/tickets`. `npm test -- --run tests/customer-api.test.ts` (5 passed), `npm run lint`, and `npm run typecheck` passed. Exact route/payload/auth headers and 401/422/429/network handling verified.
- [x] **5 — Customer authentication:** Added the sign-in form and app-memory customer session. Generic backend login errors and lockout messages are shown safely; logout calls the backend and clears client session. Focused W1/auth tests passed (4 passed), as did `npm run lint` and `npm run typecheck`.
- [x] **6 — Customer chat experience:** Added authenticated `/api/chat` turns using a stable app-level `chat_id`, accessible loading, safe errors/retry, per-answer sources, actual ticket confirmation, Talk to a person handover, New chat, and logout clearing. Route-switch test verifies chat memory across My tickets. Focused chat plus W2–W4/W6/W7/W8/D3–D5 tests passed: 26 passed, 3 deferred W5 cases skipped. `npm run lint` and `npm run typecheck` passed.
- [x] **7 — Customer ticket view:** Implemented protected My tickets with authenticated `GET /api/tickets` data, actual status/staff reply, token-isolated state, loading, empty, error/retry, and success states. Complete frontend suite: 69 passed. Lint and typecheck passed.
- [x] **8 — Customer quality and offline regression:** Verified responsive/keyboard/screen-reader behavior in automated checks, configured-backend-only calls, credential-free frontend configuration, no fabricated data, and app-level conversation retention. `npm test` 69 passed; lint, typecheck, and production build passed; latest `uv run pytest` 330 passed, 1 skipped. All 13 original RED failures are resolved. The spec and plan record implementation/offline completion separately from the pending live-acceptance gate below.
- Final review update (2026-12-24): Python suite is now 330 passed, 1 skipped; frontend suite is 69 passed; lint, typecheck, and production build passed. Commit `5429da8` strengthens A6 history assertions and covers same-customer different-chat isolation. Live W1 authentication, logout, 401/403 separation, and CORS checks passed. Pinecone index, Neon schema, persistent handover, live citations, and rendered-browser review remain unverified; see the final gate below.
- [ ] **Mandatory live-acceptance gate (W1–W8):** Do not mark Feature 7 Done until the owner confirms the intended Pinecone project/index and Neon development target, the existing help ingestion and non-destructive Alembic migration are verified there, grounded chat/ticket persistence succeeds, and browser review is completed. No data was created and no migration was applied against the unconfirmed Neon target.
- [ ] **9 — Staff RED tests (gated until Features 4–8 are merged):** Add named tests for staff authentication, pending approvals, exact approve/reject reason payloads, actual ticket triage fields, recorded refunds, log summary, and independent loading/empty/error states.
- [ ] **10 — Staff dashboard (same gate):** Implement responsive collapsible staff navigation and approval, ticket, refund, and activity views using only existing staff endpoints. Approval/rejection dialogs require a reason. Do not claim ticket reply/status operations, refund-ticket review, staff logout revocation, or unavailable status fields.
- [ ] **11 — Staff review and final verification (same gate):** Verify backend 401/403 handling, approval outcomes, actual response fields, no fabricated KPIs, responsive/accessibility states, offline tests, lint, typecheck, build, and Python regression suite.

## Acceptance-to-test and task map

| Criterion | Named test | Task |
|---|---|---:|
| AC-W1 | `test_W1_customer_login_uses_backend_contract_and_generic_failure` | 2, 4, 5 |
| AC-W2 | `test_W2_chat_disables_send_shows_typing_and_reuses_chat_id` | 2, 4, 6 |
| AC-W3 | `test_W3_answer_shows_only_returned_source_references` | 2, 6 |
| AC-W4 | `test_W4_ticket_card_uses_returned_id_and_status_only` | 2, 6 |
| AC-W5 | `test_W5_my_tickets_shows_customer_records_empty_and_error_states` | 2, 4, 7 |
| AC-W6 | `test_W6_handover_action_uses_customer_chat_contract` | 2, 6 |
| AC-W7 | `test_W7_new_chat_rotates_id_and_logout_clears_customer_session` | 2, 4, 5, 6 |
| AC-W8 | `test_W8_frontend_calls_only_configured_backend_and_has_no_service_secrets` | 2, 4, 8 |
| AC-D1 | `test_D1_theme_tokens_match_approved_palette_and_semantic_states` | 2, 3 |
| AC-D2 | `test_D2_customer_and_collapsible_staff_layouts_are_responsive` | 2, 3, 8, 10 |
| AC-D3 | `test_D3_loading_empty_error_and_toast_states_are_distinct_without_fake_records` | 2, 3, 6, 7, 10 |
| AC-D4 | `test_D4_navigation_and_live_feedback_are_keyboard_and_screen_reader_accessible` | 2, 3, 8, 10 |
| AC-D5 | `test_D5_customer_cards_do_not_invent_unavailable_order_or_refund_fields` | 2, 6, 7 |
| AC-SD1 | `test_SD1_staff_routes_require_backend_staff_session` | 9, 10 |
| AC-SD2 | `test_SD2_staff_decision_requires_reason_and_posts_exact_approval_contract` | 9, 10 |
| AC-SD3 | `test_SD3_staff_views_render_actual_ticket_triage_refund_and_log_fields` | 9, 10 |
| AC-SD4 | `test_SD4_staff_data_sections_separate_loading_empty_and_error` | 9, 10 |

## Completion evidence

For each task, record the relevant focused tests and acceptance criteria in its completion note. Do not mark the staff tasks complete before their sequencing gate is met. Final completion requires all applicable automated checks and no external service calls in tests.

### Task 3 — Design foundation

- Added CSS variables for the seven approved colors and semantic success, warning, error, and informational foreground/surface pairs. Indigo 700 is used for small white-on-primary controls to preserve AA contrast while the approved Electric Indigo remains available as the brand token.
- Added the customer-specific responsive shell with Customer chat/My tickets navigation and no staff links or operations. Staff's existing shell remains untouched.
- Added D1/D2/D4 checks for exact token values, contrast, mobile navigation, accessible labels, and workspace separation.
- Verification: customer shell tests 2 passed; frontend lint and TypeScript typecheck passed.

### Task 4 — Customer API client

- Added customer request/response types matching `copilot/api.py` exactly, including `chat_id`, source strings, the ticket projection, and customer-visible ticket fields.
- Added configured-base-URL-only fetch functions. Customer bearer tokens are attached only to protected customer routes; errors use safe UI messages and do not surface backend details.
- Verification: customer API tests 5 passed; frontend lint and TypeScript typecheck passed.

### Task 5 — Customer authentication

- Added a React customer session provider that retains the backend-issued customer token and identity in memory only. There is no localStorage or browser credential persistence.
- Added an accessible sign-in screen with customer ID and four-digit input, disabled/in-progress feedback, generic unauthorized text, and safe rate-limit feedback from the API client.
- The chat route now renders a sign-in gate when no customer session exists and the authenticated customer shell after successful login. Logout calls the existing revocation endpoint and clears session state even if the service request fails.
- Verification: focused W1 and auth/logout tests 4 passed; frontend lint and TypeScript typecheck passed.

### Task 6 — Customer chat experience

- Replaced the legacy staff-only `/chat` call with authenticated `POST /api/chat` using `{chat_id, message}` and the backend-issued customer bearer token.
- Added accessible message bubbles and typing status; Send is disabled while pending. Failed messages retain their draft and retry does not duplicate the customer bubble. Service status becomes Online only after a successful chat response.
- Rendered exact returned source strings and only the returned `{ticket_id, status}` ticket projection. The handover action sends the supported “talk to a person” phrase through the same customer endpoint; the page has no staff approval controls.
- New chat rotates the opaque chat ID and clears visible messages; logout revokes and clears the session and conversation.
- Verification: focused chat/RED selection 26 passed and 3 W5 cases skipped for task 7; frontend lint and TypeScript typecheck passed.

### Task 7 — Customer ticket view

- Added protected `/tickets`, which shares the in-memory customer sign-in and calls only authenticated `GET /api/tickets`.
- Each record shows only returned ticket ID, status, summary, and optional staff reply. No fabricated ticket/refund/order fields or counts are shown.
- Added distinct skeleton loading, empty, safe error with retry, and returned-record states. Ticket query state is keyed to the active token/request so another session's records are not displayed during a change or retry.
- Verification: complete frontend suite 69 passed; frontend lint and TypeScript typecheck passed.

### Task 8 — Customer quality and regression

- Verified the existing `frontend/.env.example` contains only the public FastAPI origin. `frontend/.env.local` remains ignored by `frontend/.gitignore`.
- Chat ID generation occurs on the first send or New chat action, not during prerender. An app-level provider retains the current chat and messages across `/chat` and `/tickets` navigation and prevents late responses from a signed-out token being appended to a new session.
- Final verification: all 69 frontend tests passed; `npm run lint`, `npm run typecheck`, and `npm run build` passed; `uv run pytest` reported 329 passed and 1 skipped. All 13 originally failing RED cases now pass. No external services are called by automated tests.
- The staff dashboard extension remains gated; the existing `/staff` route is preserved and absent from customer navigation.
