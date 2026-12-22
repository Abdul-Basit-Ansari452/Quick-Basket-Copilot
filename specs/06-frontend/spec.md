# Spec: Professional Frontend

- Feature: Phase 1 Bonus 4 — Professional Frontend
- Status: Draft; planning only

## 1. Goal

Create a professional, responsive web interface for QuickBasket Support Copilot using Next.js App Router, TypeScript, Tailwind CSS, shadcn/ui, and Lucide React. Keep customer chat and staff operations on separate pages. The browser communicates only with the existing FastAPI API and never receives an OpenAI credential.

## 2. Scope and boundaries

- Customer page: send and display a conversation using `thread_id`, start a new thread, show loading/error states, and show a neutral pending-staff-review status.
- Staff page: show the existing log summary, ticket and refund records, and pending refund approval requests observed by the frontend; staff can approve or reject with a reason.
- Use only real backend responses. No seeded sample records, invented KPIs, simulated activity, or fallback business data.
- No authentication, login, JWT, RBAC, database, RAG, Pinecone, Neon, tracing, or new backend endpoint.
- The staff page and `POST /approve` are not access-controlled in Phase 1. They are for a trusted local demonstration only and must not be presented as secure for public deployment.

## 3. Existing API contract

All requests target a configurable FastAPI base URL. Existing `copilot/api.py` exposes:

| Method and path | Request / response contract relevant to UI |
|---|---|
| `POST /chat` | Request `{thread_id: string, message: string}`. Completed response `{thread_id, status: "completed", reply: string, approval: null}`. Pending response `{thread_id, status: "approval_required", reply: null, approval: {interrupt_id, tool, args, description}}`. |
| `POST /approve` | Request `{thread_id, decision: "approve" | "reject", reason: string}`. Returns the same completed or pending response shape as `/chat`. |
| `GET /tickets` | Array of `{ticket_id, summary, category, priority, order_id}`. There is no ticket status field. |
| `GET /refunds` | Array of `{refund_id, order_id, sku, reason, amount}`. These are recorded refunds; there is no separate refund status field. |
| `GET /logs/summary` | Exactly `{messages_in, messages_out, tool_calls, tool_errors, blocked, refunds_approved, refunds_rejected, errors}`. |

FastAPI validation errors use HTTP 422; approval without a pending action uses 409; safe application failures use 500. Frontend error presentation must not assume undocumented error fields beyond FastAPI’s response body and status.

## 4. Backend capability findings and limitations

1. The backend has no endpoint to enumerate or fetch pending approvals across threads. The dashboard can list only pending approval data the current frontend instance has observed from `POST /chat` responses and retained in browser session state. It cannot show a global or cross-device queue. If a shared all-thread queue is required, that needs an explicitly approved backend capability; do not invent an endpoint or response.
2. Ticket responses have no status; refund records have no explicit status. Show only contract-backed fields. A refund record may be labeled as recorded/issued because it exists in `GET /refunds`; do not invent a processing or settlement state. Do not show ticket status.
3. The current FastAPI application has no CORS middleware. A browser served from the normal separate Next.js origin cannot call it directly until CORS is explicitly enabled for the frontend origin, or the deployment provides an approved same-origin arrangement. This is a backend/deployment integration prerequisite, not permission to add a frontend proxy or alter the API in this feature. Confirm the intended local origin and obtain approval for the smallest required backend CORS change before cross-origin browser integration.
4. Staff UI and approval API are unauthenticated in Phase 1. UI separation is navigation and presentation only, not an access-control boundary.

## 5. Functional requirements

### Customer chat

- **F1:** Maintain one client-generated opaque `thread_id` for a conversation and send it with every chat message. A new chat creates a new ID and clears the visible conversation without reusing the previous thread.
- **F2:** Render user and assistant messages as distinct accessible bubbles in chronological order. Append the assistant reply only when the API reports `completed`.
- **F3:** Disable duplicate submission while waiting, show a loading/typing indicator, and restore input after completion or error.
- **F4:** On `approval_required`, display a neutral “Waiting for staff review” state. Never render approval arguments, staff reason fields, approve buttons, or reject buttons on the customer page.
- **F5:** Show clear, nontechnical errors for network, 409, 422, and 500 responses. Preserve the draft when sending fails where practical; do not fabricate an assistant answer.
- **F6:** Support keyboard submission and accessible labels, focus visibility, live status announcements, and usable narrow-screen layout.

### Staff panel

- **F7:** Provide a staff dashboard with responsive sidebar/navigation and distinct sections for approvals, tickets, refunds, and activity summary.
- **F8:** Show pending approvals observed by this browser session, including masked/contract-provided details and their `thread_id`. Staff can submit approve or reject with a required reason through `POST /approve`. Remove or update the item only according to the returned API response; if another approval is returned, retain it as pending.
- **F9:** Show ticket records using their actual IDs, summary, category, priority, and optional order ID. Use badges for category and priority; do not show a ticket status.
- **F10:** Show refund records using actual refund ID, order ID, SKU, reason, and amount. Identify these as recorded refund records; do not imply bank settlement or other unavailable state.
- **F11:** Fetch `/logs/summary` and display its eight actual counters. Do not calculate or seed additional business metrics.
- **F12:** Each section has loading, populated, empty, and error states. A failed request must not be rendered as an empty successful result.
- **F13:** Staff controls appear only on the staff page. The customer page never exposes decision controls, even when its API response has an approval object.

### Visual and technical quality

- **F14:** Use a consistent design system with Tailwind tokens and shadcn/ui components where appropriate (buttons, cards, inputs, tables, badges, alerts, skeletons/dialogs); use Lucide icons with accessible names or decorative treatment.
- **F15:** Support desktop, tablet, and mobile widths with readable typography, consistent spacing, contrast, visible focus, and semantic landmarks/headings.
- **F16:** Read the API base URL from a public non-secret configuration value such as `NEXT_PUBLIC_API_BASE_URL`. No API key or model credential is present in browser source, environment variables, storage, or requests.
- **F17:** Keep frontend state client-side and limited to the current demonstration. Persist only the chat thread ID/conversation as needed for continuity and observed pending approvals in session storage, using the frontend-owned key `quickbasket.pendingApprovals` for the approval queue. Never persist customer content or approval data beyond the local demonstration session unless explicitly approved.

## 6. Acceptance criteria (Given / When / Then)

- **AC-01:** Given a customer opens the chat page, when the page initializes, then a new opaque `thread_id` is established and no unrelated thread history is shown.
- **AC-02:** Given a customer sends a non-empty message, when `/chat` returns `completed`, then the user message and returned assistant reply appear in order and subsequent messages reuse the same `thread_id`.
- **AC-03:** Given the customer selects New chat, when the new conversation starts, then a distinct `thread_id` is used and the prior conversation is no longer active.
- **AC-04:** Given `/chat` returns `approval_required`, when the customer page renders the result, then it shows only pending staff-review status and no approval details or decision controls.
- **AC-05:** Given the API request is in flight or fails with a network/409/422/500 response, when the UI updates, then it shows an accessible loading state or clear error, prevents duplicate submission while loading, and does not fabricate a reply.
- **AC-06:** Given staff open the dashboard, when data loads, then tickets, refunds, and all eight activity counters match actual responses from their respective GET endpoints.
- **AC-07:** Given an observed approval is pending, when staff submit approve or reject with a reason, then the frontend calls `/approve` with that thread and decision, shows the returned outcome, and never treats rejection as a refund.
- **AC-08:** Given approval continuation returns another `approval_required` response, when the staff panel updates, then it keeps the newly returned approval pending until staff decide it separately.
- **AC-09:** Given a GET endpoint returns an empty array or fails, when its section renders, then it shows a distinct empty or error state and never substitutes sample records.
- **AC-10:** Given the ticket and refund records are displayed, when a user inspects them, then only contract fields appear; no invented ticket status, refund settlement state, or fabricated dashboard count is shown.
- **AC-11:** Given a user accesses either page on desktop, tablet, or mobile and by keyboard, when they navigate and act, then landmarks, labels, contrast, focus, and controls remain usable and responsive.
- **AC-12:** Given frontend assets and network requests are inspected, when the app is built and run, then all business requests target the FastAPI base URL, no OpenAI key is exposed, and staff controls are absent from the customer page.
- **AC-13:** Given frontend and backend use different origins, when browser integration is tested, then the team first verifies the approved CORS/deployment arrangement; no unapproved proxy or backend behavior is silently introduced.
- **AC-14:** Given the Phase 1 demo is presented, when staff navigate to the staff page, then the UI clearly states that staff operations and refund approval are not access-controlled and are intended only for trusted local demonstration.

## 7. Acceptance-to-test mapping

| Criterion | Planned automated test |
|---|---|
| AC-01 | `frontend chat creates a thread without prior history` |
| AC-02 | `frontend chat posts and renders completed reply using same thread id` |
| AC-03 | `frontend new chat rotates thread id and clears active messages` |
| AC-04 | `frontend chat shows approval status without exposing staff controls or details` |
| AC-05 | `frontend chat loading and network/http errors are accessible and non-fabricated` |
| AC-06 | `staff dashboard renders actual ticket refund and log summary responses` |
| AC-07 | `staff approve and reject submit decision and reason to backend` |
| AC-08 | `staff dashboard retains next approval returned after decision` |
| AC-09 | `staff sections distinguish empty data from failed requests` |
| AC-10 | `staff records expose only backend contract fields and no invented statuses` |
| AC-11 | `customer and staff layouts expose accessible responsive navigation and controls` |
| AC-12 | `frontend API client uses configured FastAPI base and contains no model key` |
| AC-13 | `browser integration documents and verifies required CORS origin` |
| AC-14 | `staff dashboard displays unauthenticated local-demo notice` |

Tests use mocked `fetch` responses matching the exact existing FastAPI contracts; no live backend/model or fabricated business data. Browser-level checks may use the project’s chosen test tooling only after dependency approval. Build verification is a separate task.

## 8. Out of scope

Authentication, staff identity/authorization, global pending-approval discovery, ticket status, refund settlement status, API changes not approved separately, frontend API proxy, real-time updates, persistence beyond browser demonstration state, new business rules, and all Phase 2 features.
