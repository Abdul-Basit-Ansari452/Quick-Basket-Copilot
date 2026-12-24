# Spec: Phase 2 Feature 7 — Customer Web Chat

- Feature: Phase 2 Feature 7 — Customer Web Chat, with the user-approved staff dashboard visual direction recorded as a gated UI extension
- Status: Customer UI implementation and offline W1–W8 checks are complete. Final live acceptance is pending the confirmed Pinecone and Neon targets and a rendered-browser review. This feature is not marked Done. Staff dashboard bonus remains gated until Features 4–8 are merged.

## 1. Goal

Provide a premium, modern QuickBasket customer support web experience using the existing Next.js App Router application and the existing FastAPI contracts. Preserve every W1–W8 requirement, customer authentication and data isolation, agent guardrails, and backend behavior. Use real backend responses only.

## 2. Scope and boundaries

- Implement the customer portal required by W1–W8: pretend customer login, authenticated chat, current chat memory, source references, ticket details, customer ticket list, human handover, new chat, and logout.
- Apply the approved visual system in Section 5 to the customer portal and shared frontend foundation.
- Record a staff dashboard direction using the existing staff API. Its implementation is a UI extension requested by the user and is gated until Features 4–8 have been merged, matching the client brief's Bonus sequencing rule.
- Preserve existing backend routes and request/response schemas. The frontend calls the backend directly at its configured base URL; it does not call OpenAI, Pinecone, or Neon.
- Do not create fake orders, refunds, tickets, activity counts, customer names, or fallback data. Never infer an unavailable field from a label or status color.
- Do not add backend endpoints or business rules as part of this frontend feature.

## 3. Existing API contracts

The UI uses the current `copilot/api.py` contracts. Requests use Pydantic's existing names and fields; authentication is a bearer token returned by the backend.

| Method and path | Request | Response / UI use |
|---|---|---|
| `GET /api/health` | none | `{"status":"ok"}`; optional service availability check only |
| `POST /api/login` | `{customer_id, last4}` | `{token, customer_id, name}`; invalid credentials return 401 with the same generic message for either mismatch; lockout may return 429 |
| `POST /api/logout` | `Authorization: Bearer <token>` | `{ok:true}`; customer token is revoked |
| `POST /api/chat` | bearer token, `{chat_id, message}` | `{chat_id, reply, sources: string[], ticket: {ticket_id, status} | null}`; over-limit returns 429 |
| `GET /api/tickets` | customer bearer token | `{tickets: [{ticket_id, status, summary, staff_reply?}]}` for the authenticated customer only |
| `POST /api/staff/login` | `{username, password}` | `{token, role:"staff"}`; credentials are checked by the backend and are not embedded in the frontend |
| `GET /approvals` | staff bearer token | Pending in-memory approval projections `{thread_id, approval: {interrupt_id, tool, args, description}}` |
| `POST /approve` | staff bearer token, `{thread_id, decision:"approve"|"reject", reason}` | Existing `ChatResponse` with `status`, `reply`, and optional next pending approval |
| `GET /tickets` | staff bearer token | Ticket records with `ticket_id`, `summary`, `category`, `priority`, `order_id`, `language`, and `needs_human` |
| `GET /refunds` | staff bearer token | Existing paid refund records with `refund_id`, `order_id`, `sku`, `reason`, and `amount`; no settlement/status field |
| `GET /logs/summary` | staff bearer token | The existing eight log counters: `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, `errors` |

The customer chat response does not contain structured order or refund detail. `GET /api/tickets` exposes no order ID or triage fields. Staff `GET /tickets` exposes triage fields but has no separate ticket detail route. The API has no staff ticket reply/status mutation route and no staff logout/revocation route. Do not invent these contracts. The `/approvals` queue is app-instance memory, not durable across backend restarts or shared across multiple processes.

## 4. Requirements

### Required customer web chat (W1–W8)

- **W1 — Customer sign-in:** Ask for customer ID and the last four phone digits. Show a clear, generic failure message; do not reveal which field was incorrect. Respect 429 lockout responses.
- **W2 — Chat:** Show the conversation, message input, and Send control. While waiting, disable duplicate send and announce a typing/loading state. Reuse the current `chat_id` for turns in the same chat.
- **W3 — Sources:** Show each answer's source references from that response in a compact, accessible source card/row. Show no citations when the API returns none.
- **W4 — Ticket confirmation:** When the response includes a ticket, show its actual ticket ID and status. Do not create a ticket card from assistant text alone.
- **W5 — My tickets:** Show only records returned by authenticated `GET /api/tickets`, including actual status and staff reply when present. Include distinct loading, empty, and error states.
- **W6 — Human handover:** Provide a clearly named “Talk to a person” action that sends a supported handover message through the existing `/api/chat` contract. Display the returned ticket projection, if any. Do not call a staff-only operation from this control.
- **W7 — New chat and logout:** New chat generates a fresh opaque `chat_id` and clears the active visible conversation. Logout calls `/api/logout`, clears local customer session and conversation state, and returns to sign-in.
- **W8 — Safety and mobile use:** No service/API credentials are bundled into browser code. All business requests go to the configured FastAPI origin. Layout remains usable at phone widths.

### Approved visual direction (D1–D8)

- **D1 — Brand tokens:** Use CSS custom properties surfaced as Tailwind theme tokens. Required light-theme values: primary Electric Indigo `#6366F1`; secondary Violet `#8B5CF6`; sidebar Midnight Navy `#0F172A`; background Soft Slate `#F1F5F9`; card White `#FFFFFF`; accent background Soft Lavender `#EDE9FE`; primary text Deep Slate `#1E293B`.
- **D2 — Semantic states:** Define distinct success, warning, error, and informational foreground/background tokens. Pair color with text, icon, or status label; never use color alone.
- **D3 — Premium visual system:** Use Geist or Inter typography, consistent spacing and hierarchy, subtle card shadows, rounded surfaces, restrained gradients for branding/AI moments, and short unobtrusive transitions. Avoid the former green-and-white theme, excessive animation, excessive gradients, and generic dashboard filler.
- **D4 — Components:** Use existing shadcn/ui patterns and installed Lucide React icons for buttons, cards, fields, dialogs, tables, badges, alerts, skeletons, and navigation. Do not add dependencies unless the current stack cannot satisfy a documented criterion.
- **D5 — Navigation and responsiveness:** The customer portal has clear chat/ticket navigation where supported. The staff extension uses a collapsible responsive sidebar. All pages reflow for desktop, tablet, and phone layouts.
- **D6 — Feedback states:** Provide skeleton loading, meaningful empty and error states, disabled/in-progress controls, and toast or inline confirmation for completed user actions. Do not represent request failure as an empty successful response.
- **D7 — Accessibility:** Maintain accessible contrast, semantic landmarks/headings, keyboard operation, visible focus, labelled controls, and live announcements for chat/loading/action results.
- **D8 — Data honesty:** Render data cards, tables, badges, search, and filters only from actual API values. No fabricated statistics, records, customer names, ticket statuses, refund settlement statuses, or order/refund detail cards.
- A dark theme is optional and may be added only if it preserves the required palette, contrast, and interaction criteria without delaying the light theme.

### Staff dashboard UI extension (SD1–SD6)

This is explicitly included in the user-approved design direction, but its implementation remains gated by the original Bonus sequencing rule. It may use only existing staff routes and existing staff authentication.

- **SD1:** Provide a professional staff sign-in and dashboard shell. Protected data and actions require the backend-issued staff bearer token; the frontend alone is not an authorization boundary.
- **SD2:** Show pending approval requests from `GET /approvals`; approve/reject dialogs require a reason and call `POST /approve`. Show the actual returned outcome and preserve a next pending interrupt. Rejection must not be presented as a paid refund.
- **SD3:** Show actual ticket records. A ticket detail panel may show fields returned by `GET /tickets`, including category, priority, order ID if present, language, and `needs_human`. Do not claim a staff reply/status mutation is available through this API.
- **SD4:** Show actual paid refund records and their supplied fields. Label them as recorded refunds; no settlement or processing status exists in the response.
- **SD5:** Show operational summary values only from `GET /logs/summary`. Client-side search/filter may operate on the currently fetched records but must not imply server-side search or broader data.
- **SD6:** Provide independent loading, empty, error, and action feedback states. Keep staff and customer views separate. Staff credentials are posted only to the backend and are never saved in source or public frontend configuration.

## 5. Acceptance criteria (Given / When / Then)

- **AC-W1:** Given a user opens customer sign-in, when valid supplied fictional credentials are submitted, then the UI enters the authenticated customer view using the returned token/identity; when credentials fail, it shows one generic clear error without distinguishing ID from digits.
- **AC-W2:** Given an authenticated customer sends a message, when the request is pending, then Send is disabled and typing status is announced; when it completes, the returned reply is appended and later turns reuse the same `chat_id`.
- **AC-W3:** Given `/api/chat` returns source strings, when the answer renders, then those exact strings appear as source references associated with that answer.
- **AC-W4:** Given `/api/chat` returns a non-null ticket, when the response renders, then a ticket card shows its returned ticket ID and status; with null ticket, no ticket is fabricated.
- **AC-W5:** Given a customer opens My tickets, when the API returns records, none, or an error, then only the authenticated response records are shown with actual status/staff reply, or a distinct empty/error state.
- **AC-W6:** Given a customer activates Talk to a person, when the existing chat request completes, then the UI displays the returned assistant response and ticket information without exposing staff approval controls.
- **AC-W7:** Given the customer chooses New chat or Log out, when the action completes, then New chat rotates the `chat_id` and clears the active thread, while Logout revokes the customer token, clears local state, and returns to sign-in.
- **AC-W8:** Given browser assets and requests are inspected and the app is used on a phone viewport, when the app is built and exercised, then no service/API secret is bundled, business calls target the configured FastAPI backend, and all required controls remain usable at phone width.
- **AC-D1:** Given the design system is rendered, when theme tokens are inspected, then all seven approved brand colors match exactly and text/state pairs meet WCAG AA contrast for their text size; semantic states also have distinct foreground/background treatments and non-color labels.
- **AC-D2:** Given customer and staff pages are rendered at desktop, tablet, and phone widths, when navigation is used, then hierarchy, spacing, content, and collapsible sidebar behavior remain usable without horizontal overflow.
- **AC-D3:** Given chat, list, or action requests are pending, empty, failed, or successful, when state changes, then skeleton/empty/error/confirmation feedback is distinct and no sample business data is substituted.
- **AC-D4:** Given a keyboard or assistive-technology user navigates the UI, when controls and updates are used, then labels, landmarks, focus, contrast, and live status communicate the available actions and results.
- **AC-D5:** Given a response lacks order or refund detail, when a customer-facing view renders, then it does not show an invented order/refund card; the current contracts only support chat text, ticket projection, and sources for customers.
- **AC-SD1:** Given an unauthenticated or customer-only user attempts to load staff data or approve an interrupt, when the UI calls staff routes, then backend 401/403 responses are handled and staff data/actions are not treated as authorized.
- **AC-SD2:** Given authenticated staff review a pending interrupt, when approve or reject is chosen, then the reason is required, `/approve` receives the exact thread/decision/reason, and the UI reflects only the returned outcome.
- **AC-SD3:** Given staff ticket, refund, and log responses contain records, when the dashboard renders, then it displays only the real returned fields; ticket triage values are visible and no unsupported status or mutation control is shown.
- **AC-SD4:** Given a staff response is empty, delayed, or fails, when its section updates, then it shows the appropriate skeleton, empty, or error state, and a failure never appears as zero activity or an empty table.

## 6. Acceptance-to-test mapping

| Criterion | Planned automated test |
|---|---|
| AC-W1 | `W1 AC-W1 renders accessible customer ID and last-four sign-in fields`; `W1 AC-W1 shows the same generic customer login error for rejected credentials` |
| AC-W2 | `W2 AC-W2 renders sent messages, assistant replies, and an announced in-flight state`; `W2 AC-W2 reuses one chat_id for consecutive authenticated customer messages` |
| AC-W3 | `W3 AC-W3 displays exact knowledge-base source references under the answer` |
| AC-W4 | `W4 AC-W4 renders a returned ticket number and status without deriving them from reply text` |
| AC-W5 | `W5 AC-W5 provides a My tickets view for actual customer ticket records`; parameterized `W5 AC-W5 shows a distinct customer ticket empty/error state` |
| AC-W6 | `W6 AC-W6 sends the Talk to a person action through the customer chat flow`; `W6 AC-W6 keeps staff approval controls and staff navigation out of customer chat` |
| AC-W7 | `W7 AC-W7 starts a fresh customer chat and clears the previous conversation`; `W7 AC-W7 logs the customer out and removes the protected chat view` |
| AC-W8 | `W8 AC-W8 sends authenticated chat requests only to the configured customer API route`; `W8 AC-W8 keeps service credentials out of browser application source` |
| AC-D1 | `D1 AC-D1 uses all approved indigo and violet design tokens` |
| AC-D2 | `D2 AC-D2 exposes accessible responsive navigation on a phone-sized viewport` |
| AC-D3 | `D3 AC-D3 distinguishes a failed request from an empty conversation and preserves the draft` |
| AC-D4 | `D4 AC-D4 keeps chat controls labelled and announces conversation updates` |
| AC-D5 | `D5 AC-D5 shows returned refund-related answer text without inventing structured refund data` |
| AC-SD1 | `test_SD1_staff_routes_require_backend_staff_session` |
| AC-SD2 | `test_SD2_staff_decision_requires_reason_and_posts_exact_approval_contract` |
| AC-SD3 | `test_SD3_staff_views_render_actual_ticket_triage_refund_and_log_fields` |
| AC-SD4 | `test_SD4_staff_data_sections_separate_loading_empty_and_error` |

Tests should use the existing frontend test setup and mocked fetch responses matching Pydantic contracts. Automated frontend tests must not call a real model or external service. Backend authentication/authorization tests remain in the Python suite; frontend tests verify the correct requests and handling of backend responses. Add no test data that resembles a real customer.

## 7. Conflicts and capability limits

| Topic | Current finding | Planning resolution |
|---|---|---|
| Staff web interface timing | The client brief lists a staff web page under Bonus, available only after Features 4–8 are merged. | Record the approved staff UI direction now; keep staff dashboard implementation tasks gated until that sequence is satisfied. |
| Customer order/refund cards | Current customer API has no structured order or refund endpoint/fields. | Do not display order/refund cards from guessed data. A future backend contract change requires an approved specification and matching tests. |
| Customer conversation navigation | Backend has no list/history endpoint; `chat_id` preserves one conversation in agent memory. | Support current chat and New chat. Do not promise a navigable persistent conversation archive. |
| Staff ticket operations | Web API can read tickets and refund records and decide a pending agent interrupt. It does not expose ticket reply/status changes or refund-ticket review actions. | Do not present unsupported staff mutation controls. Existing terminal workflow remains outside Feature 7. |
| Staff session revocation | `/api/staff/login` exists but there is no staff logout/revocation route. | Keep staff token only in app memory and require a backend contract change before claiming server-side staff logout. |
| Approval durability | `/approvals` reflects app-process in-memory pending interrupts. | Show only returned queue entries and document that restarts/multiple workers may make them unavailable. |

## 8. Out of scope

New backend routes or response fields; structured customer order/refund cards; conversation history/archive endpoint; ticket reply/status mutation UI; staff refund-ticket lifecycle operations; staff logout API; real customer signup/password reset; JWT/RBAC redesign; online deployment; streaming; new dependencies without need; changes to refund or ticket business rules; edits to supplied customer/help/evaluation data; and Phase 2 Feature 8 work.

## 9. Final verification status (2026-12-24)

### Offline checks

- Frontend: 69 tests passed; ESLint, TypeScript typecheck, and production build passed. The 22-case Feature 7 RED test file passes, including all 13 cases that previously failed.
- Python: 330 passed and 1 skipped. The added deterministic A6 test asserts that prior-turn content reaches the model on the same customer/chat thread and that a different chat ID starts without that history.
- Automated checks use fakes and do not call OpenAI, Pinecone, Neon, or LangSmith.

### Live checks and unresolved gates

| Check | Observed result | Acceptance status |
|---|---|---|
| Customer login | Valid fictional credentials returned 200; invalid last four returned 401. | Verified live |
| Customer authorization/logout | Anonymous ticket access returned 401; a customer token on a staff route returned 403; logout returned 200 and the revoked token returned 401. | Verified live |
| CORS | Both `http://localhost:3000` and `http://127.0.0.1:3000` were allowed. | Verified live |
| Authenticated chat | Refund-related chat returned 200 with a non-empty reply. | Partial; grounding is blocked below |
| Pinecone retrieval and source references | The configured project API key authenticated, but its project listed no indexes. Configured `quickbasket-help` was absent; live retrieval produced no sources. | Not verified; user confirmation required before index creation |
| My Tickets and persistence | Neon read-only connection succeeded, but `tickets`, `refunds`, and `alembic_version` were absent; authenticated `GET /api/tickets` returned 500. The database endpoint could not be identified as the intended development branch from available configuration. | Not verified; user confirmation required before migration |
| Handover/ticket creation | Not attempted because it would write to the unconfirmed database target. | Not verified |
| Same-chat model recall | Two requests with one `chat_id` returned 200, but the live model did not reproduce a test phrase. Deterministic checkpointer tests confirm prior-turn context is present; generated wording is nondeterministic. | Backend thread wiring verified offline; live semantic recall inconclusive |
| Rendered UI | Next.js served `/chat` and `/tickets`; the computer-use browser host was unavailable. | Screenshot, viewport, and visual acceptance not verified |

Do not mark W3/W5/W6 live acceptance passed until the intended Pinecone index is confirmed and populated and the intended Neon development database is confirmed and migrated. Do not mark responsive visual acceptance passed without browser/screenshot review. Feature 4's live E1 evaluation remains unevaluated. Feature 7 staff dashboard tasks 9–11 remain deferred until Features 4–8 are merged.
