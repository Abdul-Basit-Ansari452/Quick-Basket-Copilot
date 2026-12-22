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
3. **Contract client and tests:** define types from the current Pydantic API models; implement mocked-fetch tests for success, validation/error statuses, and absence of credentials before visual pages.
4. **Shared visual foundation:** configure shadcn/ui components, responsive layout tokens, typography, accessible navigation, buttons, cards, badges, tables, alerts, and skeletons.
5. **Customer chat:** build `/chat`, thread state, new chat, message rendering/input, loading/error states, and status-only pending approval display. Test same-thread and rotated-thread requests.
6. **Staff dashboard data:** build typed GET integrations and independent loading/empty/error states for tickets, refunds, and log summary. Use actual backend values only.
7. **Staff approvals:** render locally observed pending requests; submit approve/reject with reason through existing `/approve`; process completed/next-pending outcomes without exposing controls on `/chat`.
8. **Responsive/accessibility review:** test keyboard, screen-reader labels/live status, focus, contrast, narrow screens, staff warning, and customer/staff separation.
9. **Verification:** run frontend unit/component tests, lint/typecheck, production build, and the existing `uv run pytest` backend regression suite. Inspect bundles and requests for secrets, ensure datasets/backend contracts unchanged, update tasks, review diff/status, and create one commit per task as required by project instructions.

## 5. Verification commands (to establish during setup)

Expected frontend commands after setup (exact package manager scripts must be recorded by the setup task):

```text
frontend package-manager test
frontend package-manager lint
frontend package-manager typecheck
frontend package-manager build
uv run pytest
```

No command may require an OpenAI key for automated frontend or backend tests. Manual integration requires the FastAPI server and approved CORS/origin arrangement; use only fictional project records.
