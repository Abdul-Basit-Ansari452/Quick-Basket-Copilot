# Plan: Professional Frontend

- Spec: `specs/06-frontend/spec.md`
- Status: Draft; planning only

## 1. Approach

Build a separate `frontend/` Next.js App Router application with TypeScript, Tailwind CSS, shadcn/ui, and Lucide React. Keep page components presentational and use a typed client-side API module to call only the existing FastAPI routes. No API credentials enter the browser. Do not alter backend behavior while planning frontend work.

## 2. Architecture

```text
frontend/app/chat/page.tsx       customer chat route
frontend/app/staff/page.tsx      staff dashboard route
frontend/components/             chat, nav, records, status and summary UI
frontend/lib/api.ts              typed fetch client for existing FastAPI API
frontend/lib/types.ts            request/response contracts matching copilot/api.py
frontend/lib/chat-state.ts       thread and pending approval client state helpers
```

- **Customer route (`/chat`):** responsive chat shell, conversation list/current thread, user/assistant bubbles, input, send/new-chat actions, busy indicator, error alert, and pending staff-review status. It must not render `approval.args`, reason fields, or decision controls.
- **Staff route (`/staff`):** dashboard shell with responsive sidebar or mobile navigation; approval queue, ticket table/list, recorded refund table/list, log summary cards, and explicit trusted-local-demo warning.
- **Shared components:** accessible Button, Card, Input/Textarea, Badge, Alert, Skeleton, Table, and sidebar/navigation built from shadcn/ui conventions and Lucide icons. Maintain a consistent spacing, type, color, focus, and status system.
- **API client:** typed functions for `POST /chat`, `POST /approve`, `GET /tickets`, `GET /refunds`, and `GET /logs/summary`. Base URL comes from `NEXT_PUBLIC_API_BASE_URL`; validate its presence and show a configuration error rather than silently fabricating data.
- **Thread state:** use `crypto.randomUUID()` or an equivalent browser-safe opaque ID. Preserve the active thread for refresh continuity if desired. New chat always rotates the ID. Do not send an API approval decision from `/chat`.
- **Approval queue limitation:** keep approvals observed by the current browser instance in session-level client state. There is no backend GET endpoint for the queue, so the dashboard cannot list requests from other browsers or sessions. Keep customer-facing rendering status-only. A global queue is blocked on an approved backend API addition.
- **Request lifecycle:** show loading per relevant action, disable duplicate submit, parse documented response variants, and separate empty responses from errors. Do not use sample records or hard-coded counter values.

## 3. Browser-to-backend integration prerequisite

The current FastAPI app defines no CORS middleware. A normal Next.js development origin (for example port 3000) calling FastAPI (for example port 8000) directly will be blocked by the browser’s same-origin policy unless the backend is explicitly configured to allow the frontend origin. Before implementing integration, verify the actual run/deployment origins and obtain approval for the minimal allowlisted CORS change or an approved same-origin deployment arrangement. Do not add a Next.js proxy, wildcard CORS, or new backend endpoint by assumption.

## 4. Sequential implementation and TDD order

1. **Confirm integration prerequisites:** review actual endpoint schemas, choose the local origins, record the pending-queue and CORS limits; resolve required backend CORS approval before browser integration.
2. **Frontend setup:** initialize `frontend/` with the specified stack, minimal dependencies, strict TypeScript, Tailwind, App Router, and test/build scripts. Preserve the Python project and root workflow.
3. **Contract tests (RED):** write the named mocked-fetch tests for all current endpoint request and response contracts, HTTP/network failures, and credential absence. Verify the missing client causes implementation-related test failures without collection errors.
4. **API client:** define frontend types from the current Pydantic models and implement typed calls to only the five existing API routes.
5. **Shared visual foundation:** configure shadcn/ui components, responsive layout tokens, typography, accessible navigation, buttons, cards, badges, tables, alerts, and skeletons.
6. **Customer chat:** build `/chat`, thread state, new chat, message rendering/input, loading/error states, and status-only pending approval display. Test same-thread and rotated-thread requests.
7. **Staff dashboard data:** build typed GET integrations and independent loading/empty/error states for tickets, refunds, and log summary. Use actual backend values only.
8. **Staff approvals:** render locally observed pending requests; submit approve/reject with reason through existing `/approve`; process completed/next-pending outcomes without exposing controls on `/chat`.
9. **Responsive/accessibility review:** test keyboard, screen-reader labels/live status, focus, contrast, narrow screens, staff warning, and customer/staff separation.
10. **Verification:** run frontend unit/component tests, lint/typecheck, production build, and the existing `uv run pytest` backend regression suite. Inspect bundles and requests for secrets, ensure datasets/backend contracts unchanged, update tasks, review diff/status, and create one commit per task as required by project instructions.

## 5. Verification commands

Frontend setup uses npm, Vitest 5 with jsdom and Testing Library, ESLint, TypeScript, and Next.js App Router. Run:

```powershell
cd frontend
npm test
npm run lint
npm run typecheck
npm run build
cd ..
uv run pytest
```

No command may require an OpenAI key for automated frontend or backend tests. Manual integration requires the FastAPI server and approved CORS/origin arrangement; use only fictional project records.
