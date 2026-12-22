# Tasks: Professional Frontend

- Spec: `specs/06-frontend/spec.md`
- Plan: `specs/06-frontend/plan.md`
- Status: Complete; all implementation and verification tasks passed

Follow SDD/TDD in sequence. Use mocked backend responses matching Pydantic contracts. Never call a real model/API in tests. Preserve business rules, privacy, guardrails, and refund approval. Staff access remains unauthenticated and is for trusted local demonstration only.

## Sequential tasks

- [x] **1 (contract and integration review):** Verify the five existing API contracts and actual ticket/refund fields. Specify explicit frontend-origin CORS and read-only `GET /approvals` as the minimum staff queue capability. | `specs/05-backend/`, `specs/06-frontend/`
- [x] **2 (frontend setup):** Initialize `frontend/` with Next.js App Router, TypeScript, Tailwind, shadcn/ui, Lucide, Vitest, and lint/typecheck/build scripts. Configure only public backend URL. | `frontend/`
- [x] **3 (initial RED tests):** Add 29 mocked-fetch/component tests for existing endpoint con
tracts, chat, staff records, approvals, loading/error behavior, and credential absence. Initial run: 29 failures expected because implementation modules/pages were absent. | `frontend/tests/`
- [x] **4 (backend/frontend integration):** Add and pass RED tests for read-only `/approvals` (listing, privacy, no mutation, removal after decision), explicit CORS allowlist, denied origins, and wildcard rejection. Implement the endpoint and CORS allowlist while preserving five existing contracts and HITL flow. `tests/test_api.py`: 15 passed; complete Python suite: 198 passed. Commits: `d0ea0ca` specifications/tests, `d1e82bb` backend integration. | `tests/test_api.py`, `copilot/api.py`, `specs/05-backend/`
- [x] **5 (API client):** Implement typed client calls to `/chat`, `/approve`, `/approvals`, `/tickets`, `/refunds`, and `/logs/summary`, plus safe HTTP/network/configuration error handling. `npm test -- tests/api.test.ts`: 12 passed; lint and typecheck passed. | `frontend/lib/api.ts`, `frontend/lib/types.ts`
- [x] **6 (design system):** Add the QuickBasket palette, typography tokens, responsive shared shell, accessible mobile navigation, shadcn button integration, cards, badges, alerts, and skeletons. `npm test -- tests/shell.test.tsx`: 2 passed; lint and typecheck passed. | `frontend/components/`, `frontend/app/globals.css`
- [x] **7 (customer chat):** Build responsive chat messages, same-thread conversation, new chat, loading/typing/error states, and neutral pending staff-review status. No decision controls or approval details. `npm test -- tests/chat.test.tsx`: 7 passed; lint and typecheck passed. | `frontend/app/chat/`, `frontend/components/`, tests
- [x] **8 (staff data views):** Build dashboard navigation and sections for actual pending approvals, tickets, refunds, and log counters. Include independent loading, empty, and error states and trusted-local-demo warning. Use contract fields only. Targeted staff read-state tests: 8 passed; lint and typecheck passed. | `frontend/app/staff/`, `frontend/components/`, tests
- [x] **9 (staff approval actions):** Submit approve/reject with a required reason through `/approve`, remove completed decisions, and retain the next pending interrupt returned by the backend. Never imply refund settlement. Staff tests: 13 passed; lint and typecheck passed. | `frontend/app/staff/`, `frontend/lib/`, tests

- [x] **10 (responsive/accessibility):** Use responsive mobile/desktop navigation, semantic landmarks, labelled controls, live loading/conversation states, visible focus styles, and separate customer/staff routes. Add Ctrl/Command+Enter keyboard coverage and remove external font fetching. Chat/shell: 10 passed; lint and typecheck passed. | `frontend/app/`, `frontend/components/`, tests
- [x] **11 (final verification):** `npm test`: 35 passed; `npm run lint`: passed; `npm run typecheck`: passed; `npm run build`: passed; `uv run pytest`: 198 passed. Reviewed API contracts, browser credential handling, generated app, unchanged supplied datasets, and Git status. | `frontend/`, `specs/06-frontend/`

## Acceptance-to-test checklist

| Criterion | Named test | Task |
|---|---|---:|
| AC-01 | `frontend chat creates a thread without prior history` | 7 |
| AC-02 | `frontend chat posts and renders completed reply using same thread id` | 7 |
| AC-03 | `frontend new chat rotates thread id and clears active messages` | 7 |
| AC-04 | `frontend chat shows approval status without exposing staff controls or details` | 7, 10 |
| AC-05 | `frontend chat loading and network/http errors are accessible and non-fabricated` | 3, 7 |
| AC-06 | `staff dashboard renders actual ticket refund and log summary responses` | 5, 8 |
| AC-07 | `staff approve and reject submit decision and reason` | 5, 9 |
| AC-08 | `staff dashboard retains next approval returned after decision` | 9 |
| AC-09 | `staff sections distinguish empty data from failed requests` | 8 |
| AC-10 | `staff records expose only backend contract fields and no invented statuses` | 5, 8 |
| AC-11 | `customer and staff layouts expose accessible responsive navigation and controls` | 6, 10 |
| AC-12 | `frontend API client uses configured base and contains no model key` | 2, 5, 11 |
| AC-13 | `backend CORS allows only configured frontend origins` | 4, 11 |
| AC-14 | `staff dashboard displays unauthenticated local-demo notice` | 8 |
| AC-15 | `staff dashboard loads pending approvals from read-only backend queue` | 4, 5, 8 |

