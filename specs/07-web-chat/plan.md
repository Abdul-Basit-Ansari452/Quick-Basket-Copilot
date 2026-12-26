# Plan: Phase 2 Feature 7 — Customer Web Chat

- Spec: `specs/07-web-chat/spec.md`
- Status: W1–W8 implementation and offline checks are complete. Final live acceptance remains pending Pinecone/Neon target confirmation and rendered-browser review; the feature is not marked Done. Staff dashboard extension remains gated by the original Bonus sequencing rule.

## 1. Approach

Build on the existing `frontend/` Next.js App Router, TypeScript, Tailwind, shadcn/ui, Lucide React, and Vitest setup. First add the W1–W8 customer portal against existing `/api/*` contracts. Apply the approved visual system as shared tokens and accessible components. The user-approved staff dashboard design is documented, but implementation remains gated until Features 4–8 are merged under the original Bonus sequencing rule; when unblocked, it must call only existing staff routes.

Keep all service credentials on the backend. Use deterministic mocked fetch responses in automated tests. Do not change Pydantic contracts or business logic to fit UI assumptions.

## 2. Proposed architecture

```text
frontend/app/                 App Router pages and route-level state
frontend/components/          Customer chat, source, ticket, form, nav, and feedback components
frontend/components/ui/       Existing shadcn/ui primitives, extended only when needed
frontend/lib/api.ts           Existing Phase 1 staff API client; preserve its contracts
frontend/lib/customer-api.ts  Typed fetch functions for the current customer FastAPI contracts
frontend/lib/customer-types.ts Customer Pydantic request/response types
frontend/lib/customer-session.tsx In-memory customer token and identity provider
frontend/lib/chat-state.ts    Opaque chat_id creation and current-chat state transitions
frontend/app/globals.css      Approved CSS variables and Tailwind-facing design tokens
frontend/tests/               Mocked contract, component, responsive/accessibility, and state tests
```

Use app-level state for the current authenticated customer session and chat so internal navigation preserves the active thread. Do not put service credentials or staff passwords in browser configuration. Keep customer and staff identity state separate. Customer logout calls the existing revoke endpoint and clears client state. No staff logout route exists; staff token remains in memory only, and the UI must not claim that backend staff credentials were revoked.

### Customer portal

- Sign-in view with customer ID and last-four fields; only generic backend failure text is shown.
- Chat view with chronological user/assistant bubbles, text input, Send, in-flight typing status, answer-specific sources, and ticket confirmation card from actual response fields.
- My tickets view uses authenticated customer projection only.
- Human handover uses the existing `/api/chat` request with a supported handover message; it does not call staff endpoints.
- New chat rotates `chat_id`. Conversation navigation/history is not promised because there is no list-history API.
- Order/refund detail cards are omitted because the current customer response schema does not supply structured order/refund fields.

### Staff dashboard extension (gated)

- Backend staff login before any staff read or mutation; bearer token sent to protected existing routes.
- Collapsible sidebar/compact navigation for approvals, tickets, refunds, and activity summary.
- Pending approval cards/dialogs sourced from `/approvals`, with required reason for `/approve`.
- Ticket list/detail panel sourced from `/tickets`, using its actual triage values.
- Recorded refund table sourced from `/refunds`; no fabricated settlement status.
- Activity cards sourced from `/logs/summary`; no derived or seeded KPI.
- No ticket reply/status mutations, no refund-ticket queue actions, and no server-side staff logout claim because those contracts are absent.

## 3. Visual system and interaction rules

Define CSS custom properties and map them to Tailwind theme utilities:

| Token | Value |
|---|---|
| `--primary` | `#6366F1` Electric Indigo |
| `--secondary` | `#8B5CF6` Violet |
| `--sidebar` | `#0F172A` Midnight Navy |
| `--background` | `#F1F5F9` Soft Slate |
| `--surface` | `#FFFFFF` |
| `--accent` | `#EDE9FE` Soft Lavender |
| `--foreground` | `#1E293B` Deep Slate |

Add semantic success, warning, error, and info foreground/background tokens with accessible contrast. Use Geist or Inter without introducing remote font fetching. Prefer existing shadcn/ui and Lucide components; avoid adding dependencies. Use restrained AI accent gradients only where they reinforce identity. Prefer subtle elevation, rounded cards, consistent compact spacing, and brief transitions. Respect reduced-motion preferences. Keep skeletons, empty states, errors, and success feedback visually distinct and data-honest.

## 4. Backend integration details

Configure the existing public `NEXT_PUBLIC_API_BASE_URL` value to the FastAPI origin. It is an address, never a credential. The browser sends business requests only to that origin; existing backend CORS settings determine whether the origin is allowed.

Implement typed client functions for:

1. `POST /api/login` and `POST /api/logout`.
2. `POST /api/chat` and `GET /api/tickets` with customer bearer token.
3. Staff extension only after its sequencing gate: `POST /api/staff/login`, `GET /approvals`, `POST /approve`, `GET /tickets`, `GET /refunds`, and `GET /logs/summary` with staff bearer token.

Treat 401/403/422/429 and network/5xx failures as errors, not empty data. Display safe user-facing text and do not expose raw internals. Preserve actual API fields. Search/filter, if added, is client-side over the current returned dataset only. Do not render order/refund cards for customers without a corresponding structured response contract.

## 5. Test strategy

- Mock `fetch` and use fixtures that match the current FastAPI schemas exactly; use only supplied fictional identifiers or synthetic non-sensitive test strings.
- Cover W1–W8 and design acceptance criteria D1–D5 with named tests listed in `spec.md`.
- Add gated staff tests for SD1–SD4 covering auth, exact approval payload, actual ticket triage/refund/log values, and request states.
- Verify no browser bundle/config contains `OPENAI_API_KEY`, Pinecone credentials, database URL/password, or staff password.
- Verify no unsupported order/refund card or ticket mutation control is rendered.
- Run frontend tests, lint, typecheck, production build, and `uv run pytest` regression suite. Tests must remain offline.

## 6. Sequential implementation tasks

1. Reconfirm Feature 7 W1–W8 contracts, current frontend structure, existing app routes, and gate for the user-approved staff dashboard extension. Complete.
2. Add and commit mocked RED tests for customer login, chat lifecycle, sources, ticket data, handover, logout, design tokens, accessibility/responsiveness, data honesty, and safe errors. Commit `6ba32e1`; 20 new cases, 13 expected RED failures.
3. Define the approved theme tokens and shared accessible customer primitives without adding unnecessary packages.
4. Add typed customer API functions and safe failure handling for login, logout, chat, and tickets. Preserve existing `lib/api.ts` staff contracts.
5. Implement customer sign-in/logout and in-memory session state using the existing backend contract.
6. Implement authenticated customer chat using `chat_id`, message UI, typing/error states, sources, ticket card, handover, and New chat.
7. Implement My tickets with actual ticket fields and independent loading/empty/error states; verify unsupported order/refund details are absent.
8. Complete responsive/accessibility review and customer security checks; preserve existing API contracts and phase functionality.
9. After Features 4–8 are merged, implement the approved staff dashboard extension against the existing staff login, approval, ticket, refund, and summary routes.
10. Add staff-specific loading/empty/error/action tests; verify actual triage fields and lack of unsupported ticket mutations or refund statuses.
11. Run all frontend tests, lint, typecheck, production build, Python regression tests, and final secret/data/diff review; update task/spec status only for verified work.

## 7. Verification commands

```powershell
cd frontend
npm test
npm run lint
npm run typecheck
npm run build
cd ..
uv run pytest
```

No automated test requires OpenAI, Pinecone, Neon, LangSmith, or a live FastAPI service. Manual browser integration uses the configured backend URL and explicitly allowed frontend origin.

## 8. Implementation evidence

- Customer sign-in uses the existing `POST /api/login` contract. The token and identity remain in app-memory state; logout calls `POST /api/logout` and clears session and chat state.
- The app-level customer provider keeps the active `chat_id` and visible messages across navigation between `/chat` and `/tickets`. It creates an opaque chat ID only on the first send or New chat action, which keeps Next.js prerendering deterministic.
- Customer backend origin is configured with `NEXT_PUBLIC_API_BASE_URL`; the existing `frontend/.env.example` contains only the local origin and no service credentials.
- Offline verification: frontend suite 69 passed; lint, typecheck, and production build passed; latest `uv run pytest` 330 passed, 1 skipped.
- The existing staff route and behavior remain available at `/staff`; the customer shell does not link to staff operations. The approved staff dashboard bonus remains gated and was not implemented.

## 9. Final verification record (2026-12-24)

- Offline: frontend 69 passed; Python 330 passed, 1 skipped; lint, typecheck, and production build passed. Feature 7's 22 RED tests pass, including the 13 original failures.
- Live authentication, logout, customer/staff separation, and explicit CORS origins passed. Authenticated chat returned 200, but no source references were returned because the valid Pinecone project key lists no indexes and the configured index is absent.
- The 2026-12-24 check found no Feature 6 tables or Alembic revision. A later read-only check (2026-12-26) found `tickets`, `refunds`, and `alembic_version` in `neondb/public`, with revision `0001_tickets_refunds` equal to head and zero ticket/refund rows. C-101 login and `GET /api/tickets` returned HTTP 200 with zero tickets. This verification did not apply a migration or create a ticket; the endpoint still is not confirmed as the intended development target, so persistence and handover writes remain unverified.
- Deterministic A6 tests verify same-thread history reaches the model and different customer/chat threads remain isolated. Live model wording did not repeat the test phrase, so semantic recall was not asserted from that nondeterministic response.
- Browser/screenshot host was unavailable. `/chat` and `/tickets` served over localhost, but no screenshot or 1440/1024/768/390 viewport review is claimed.
- Staff dashboard tasks 9–11 remain deferred until Features 4–8 are merged. Do not mark the final mandatory feature acceptance complete until the live service and rendered-browser gates above are satisfied.
