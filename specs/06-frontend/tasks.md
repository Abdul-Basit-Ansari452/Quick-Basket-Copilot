# Tasks: Professional Frontend

- Spec: `specs/06-frontend/spec.md`
- Plan: `specs/06-frontend/plan.md`
- Status: Setup complete; RED acceptance tests in progress

Follow SDD/TDD in sequence. Write and run the named failing criterion tests before implementing each behavior. Use mocked FastAPI fetch contracts for automated tests; no real model/API calls. Preserve the existing Python backend, its business rules, guardrails, privacy, and approval gate. Keep staff controls separate from customer chat. Do not use fabricated dashboard records or counters.

## Sequential tasks


- [x] **1 (API and deployment prerequisite):** Recheck `copilot/api.py` and all five response contracts; document that pending approvals have no enumeration endpoint and tickets/refunds have no status fields. Confirm frontend/backend origins and obtain approval for the minimal CORS or same-origin arrangement before browser requests. Do not implement an unapproved proxy/API change. Contract review is complete; direct browser integration remains blocked on resolving CORS/origin. | `specs/06-frontend/spec.md`, `specs/06-frontend/plan.md`
- [x] **2 (frontend setup):** Initialize only `frontend/` as a Next.js App Router TypeScript app with Tailwind CSS, shadcn/ui, Lucide React, strict typing, Vitest/jsdom/Testing Library, and lint/typecheck/build scripts. Configure the FastAPI base URL as a public URL only; add no secret. Preserve the root Python project. | `frontend/` configuration
- [ ] **3 (API types/client, RED):** Add named mocked-fetch tests for all five API calls, exact request/response union shapes, safe HTTP/network errors, and no credential exposure. Then implement typed API client and contract types using the existing API only. | `frontend/lib/api.ts`, `frontend/lib/types.ts`, frontend tests
- [ ] **4 (accessible design system):** Add consistent responsive shell, colors, typography, spacing, buttons, cards, inputs, badges, alerts, skeletons, tables, and accessible sidebar/mobile navigation from shadcn/ui patterns and Lucide icons. | `frontend/components/`, `frontend/app/globals.css`
- [ ] **5 (customer chat, RED then implementation):** Add tests for new/current thread behavior, request reuse of `thread_id`, completed replies, loading, error, retry/draft behavior, and status-only approval response. Implement customer chat page with message bubbles, input/send, new chat, typing indicator, and no approval/rejection controls or approval details. | `frontend/app/chat/`, `frontend/components/chat*`, frontend tests
- [ ] **6 (staff read views, RED then implementation):** Add tests for actual ticket/refund/log data, all eight counters, accessible category/priority badges, and independent loading/empty/error states. Implement the dashboard navigation, tickets, recorded refunds, activity cards, and trusted-local-demo security notice. Do not invent ticket/refund statuses or extra metrics. | `frontend/app/staff/`, `frontend/components/staff*`, frontend tests
- [ ] **7 (approval UI, RED then implementation):** Test decisions and required reason payloads, pending-to-completed transitions, another returned pending action, and rejection behavior. Implement a staff-only queue from approval responses observed in the current browser session; submit `POST /approve` and do not imply a global queue or refund settlement. | `frontend/app/staff/`, `frontend/lib/`, frontend tests
- [ ] **8 (responsive/accessibility):** Test mobile/tablet/desktop layouts, keyboard operation, labels, focus visibility, live announcements, contrast, and that customer routes never expose staff controls. Correct accessibility/responsive defects without changing API or rules. | `frontend/app/`, `frontend/components/`, frontend tests
- [ ] **9 (build/regression/security review):** Run frontend tests, lint, typecheck, production build, and `uv run pytest`. Verify no OpenAI key in client bundle, no external/model requests, no fabricated data, no changes to supplied datasets, API contract fidelity, and correct CORS prerequisite. Update this checklist and review diffs/status. | `frontend/`, `specs/06-frontend/`

## Acceptance-to-test checklist

| Criterion | Planned named test | Task |
|---|---|---|
| AC-01 | `frontend chat creates a thread without prior history` | 5 |
| AC-02 | `frontend chat posts and renders completed reply using same thread id` | 5 |
| AC-03 | `frontend new chat rotates thread id and clears active messages` | 5 |
| AC-04 | `frontend chat shows approval status without exposing staff controls or details` | 5, 8 |
| AC-05 | `frontend chat loading and network/http errors are accessible and non-fabricated` | 3, 5 |
| AC-06 | `staff dashboard renders actual ticket refund and log summary responses` | 3, 6 |
| AC-07 | `staff approve and reject submit decision and reason to backend` | 3, 7 |
| AC-08 | `staff dashboard retains next approval returned after decision` | 7 |
| AC-09 | `staff sections distinguish empty data from failed requests` | 3, 6 |
| AC-10 | `staff records expose only backend contract fields and no invented statuses` | 3, 6 |
| AC-11 | `customer and staff layouts expose accessible responsive navigation and controls` | 4, 8 |
| AC-12 | `frontend API client uses configured FastAPI base and contains no model key` | 2, 3, 9 |
| AC-13 | `browser integration documents and verifies required CORS origin` | 1, 9 |
| AC-14 | `staff dashboard displays unauthenticated local-demo notice` | 6 |
