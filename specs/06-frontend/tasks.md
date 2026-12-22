# Tasks: Professional Frontend

- Spec: `specs/06-frontend/spec.md`
- Plan: `specs/06-frontend/plan.md`
- Status: Setup and RED testing complete; feature implementation pending

Follow SDD/TDD in sequence. Write and run the named failing criterion tests before implementing each behavior. Use mocked FastAPI fetch contracts for automated tests; no real model/API calls. Preserve the existing Python backend, its business rules, guardrails, privacy, and approval gate. Keep staff controls separate from customer chat. Do not use fabricated dashboard records or counters.

## Sequential tasks


- [x] **1 (API and deployment prerequisite):** Recheck `copilot/api.py` and all five response contracts; document that pending approvals have no enumeration endpoint and tickets/refunds have no status fields. Confirm frontend/backend origins and obtain approval for the minimal CORS or same-origin arrangement before browser requests. Do not implement an unapproved proxy/API change. Contract review is complete; direct browser integration remains blocked on resolving CORS/origin. | `specs/06-frontend/spec.md`, `specs/06-frontend/plan.md`
- [x] **2 (frontend setup):** Initialize only `frontend/` as a Next.js App Router TypeScript app with Tailwind CSS, shadcn/ui, Lucide React, strict typing, Vitest/jsdom/Testing Library, and lint/typecheck/build scripts. Configure the FastAPI base URL as a public URL only; add no secret. Preserve the root Python project. | `frontend/` configuration

- [x] **3 (API contract RED):** Add named mocked-fetch tests for all five API routes, exact request/response shapes, HTTP 409/422/500 and network errors, and credential absence. Verify failures are missing-client/page implementation failures with no collection errors. `npm test`: 29 tests collected, all 29 failed as expected. | `frontend/tests/api.test.ts`, `frontend/tests/chat.test.tsx`, `frontend/tests/staff.test.tsx`
- [ ] **4 (API client):** Implement typed request/response contracts and client calls to the existing five endpoints only; make contract tests pass. | `frontend/lib/api.ts`, `frontend/lib/types.ts`, frontend tests
- [ ] **5 (accessible design s
ystem):** Add consistent responsive shell, colors, typography, spacing, buttons, cards, inputs, badges, alerts, skeletons, tables, and accessible sidebar/mobile navigation from shadcn/ui patterns and Lucide icons. | `frontend/components/`, `frontend/app/globals.css`
- [ ] **6 (customer chat):** Implement customer chat page with message bubbles, input/send, thread memory, new chat, typing indicator, clear errors, and status-only approval response. Keep controls and approval arguments out of customer UI. | `frontend/app/chat/`, `frontend/components/chat*`, frontend tests
- [ ] **7 (staff read views):** Display actual ticket/refund/log data with category/priority badges and independent loading/empty/error states. Implement dashboard navigation and trusted-local-demo warning. Do not invent ticket/refund statuses or metrics. | `frontend/app/staff/`, `frontend/components/staff*`, frontend tests
- [ ] **8 (approval UI):** Implement a staff-only queue from approval responses observed in the current browser session; submit approve/reject with a reason and process completed/next-pending results. Do not imply a global queue or refund settlement. | `frontend/app/staff/`, `frontend/lib/`, frontend tests
- [ ] **9 (responsive/accessibility):** Verify mobile/tablet/desktop layouts, keyboard operation, labels, focus visibility, live announcements, contrast, and route separation. | `frontend/app/`, `frontend/components/`, frontend tests
- [ ] **10 (build/regression/security review):** Run frontend tests, lint, typecheck, production build, and `uv run pytest`. Verify no OpenAI key in client bundle, no external/model requests, no fabricated data, no dataset changes, API fidelity, and correct CORS prerequisite. | `frontend/`, `specs/06-frontend/`

## Acceptance-to-test checklist

| Criterion | Planned named test | Task |
|---|---|---|
| AC-01 | `frontend chat creates a thread without prior history` | 6 |
| AC-02 | `frontend chat posts and renders completed reply using same thread id` | 6 |
| AC-03 | `frontend new chat rotates thread id and clears active messages` | 6 |
| AC-04 | `frontend chat shows approval status without exposing staff controls or details` | 6, 9 |
| AC-05 | `frontend chat loading and network/http errors are accessible and non-fabricated` | 3, 6 |
| AC-06 | `staff dashboard renders actual ticket refund and log summary responses` | 3, 4, 7 |
| AC-07 | `staff approve and reject submit decision and reason to backend` | 3, 4, 8 |
| AC-08 | `staff dashboard retains next approval returned after decision` | 8 |
| AC-09 | `staff sections distinguish empty data from failed requests` | 3, 7 |
| AC-10 | `staff records expose only backend contract fields and no invented statuses` | 3, 4, 7 |
| AC-11 | `customer and staff layouts expose accessible responsive navigation and controls` | 5, 9 |
| AC-12 | `frontend API client uses configured FastAPI base and contains no model key` | 2, 3, 4, 10 |
| AC-13 | `browser integration documents and verifies required CORS origin` | 1, 10 |
| AC-14 | `staff dashboard displays unauthenticated local-demo notice` | 7 |
