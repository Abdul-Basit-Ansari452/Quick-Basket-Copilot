# Plan: Phase 2 Feature 6 — Tickets and Refunds

- Spec: `specs/06-tickets-refunds/spec.md`
- Status: Implementation in progress; approved T6 and staff-role extensions are recorded; tasks 1–10 are complete; Neon remains untouched

## 1. Implementation approach

Implement the existing Feature 5 `desk` boundary as a persistent SQLAlchemy repository-backed `TicketDesk`, while leaving money eligibility and issuance decisions in the existing plain-Python `Store`. Use the approved Neon PostgreSQL/Psycopg 3 configuration and Alembic migrations in production. Preserve the Phase 1 Store and API public return shapes; add only injection points needed to persist their existing records. Do not duplicate triage or customer identity logic from Feature 5.

The work is test-first and sequential. Each implementation task begins with its named offline RED test(s), implements only the matching contract, verifies the criterion, and then runs the complete offline Python suite. The approved T13 role authorization and T6 ticket fields are explicit extensions recorded in the spec.

## 2. Proposed architecture

```text
copilot/config.py
  get_database_engine() -> lazy SQLAlchemy Engine from DATABASE_URL
                 |
copilot/db.py: Base + session factory / scoped session lifecycle
                 |
alembic/ revisions -> PostgreSQL schema
                 |
copilot/models.py: Ticket + Refund ORM records
                 |
copilot/repositories.py: transaction and persistence queries
          /                         \
copilot/tickets.py: TicketDesk      copilot/store.py: existing rule authority
          |                          |
Feature 5 customer agent/API       R7–R14 checks and issue_refund
  customer-scoped desk calls         |
  T4/T5 handover and R19–R23        +-- paid refund repository insert
          |                          +-- durable R13 duplicate check
          +-- T7 dedupe / note / ticket metadata
          |
copilot/cli.py: staff tickets, detail, reply, status, approve, reject
copilot/api.py: customer/staff role sessions + guarded existing staff routes
copilot/logs.py + copilot/tracing.py: existing privacy-safe event/export boundary
```

`copilot/config.py` remains the only environment/client construction point. It reads `STAFF_USERNAME` and `STAFF_PASSWORD` from the backend environment; `.env.example` contains empty placeholders. Staff login compares configured credentials without logging them and issues a random opaque bearer token held in a server-side staff-role session map. Customer tokens cannot be promoted or submitted as staff tokens. All existing staff routes (`/chat`, `/approve`, `/approvals`, `/tickets`, `/refunds`, `/logs/summary`) require a staff role: missing/invalid bearer tokens return 401; valid customer tokens return 403. The new `POST /api/staff/login` is the only added route.

`copilot/db.py` owns declarative metadata and creates a session factory from the existing engine factory; it must not connect on import. Its scoped unit-of-work commits on normal exit and rolls back on any exception. `copilot/models.py` contains only SQLAlchemy records. `copilot/repositories.py` owns transaction-scoped CRUD, uniqueness and query operations. `copilot/tickets.py` preserves the technical public desk names and returns while adding `language` and `needs_human` to create/get/staff-detail ticket records. `Store` remains authoritative for R7–R14 and gets an injected persistent refund repository/transaction seam while retaining its current no-repository in-memory behavior for Phase 1 callers and tests.

Create one session per repository operation or API/CLI unit-of-work and always close it. For a compound staff approval, share one transaction between the Store's final refund recheck/insert and the ticket's resolved update; commit both or roll both back. API import/app construction stays lazy and test dependency injection remains available. Customer-facing repository calls always receive the authenticated `customer_id` from Feature 5's verified session/context, never a model or request-supplied identity.

## 3. Database design to implement

Use the exact table/field decisions in `spec.md` §4. The initial migration creates:

1. **`tickets`** — internal PK; unique public `ticket_id`; customer/order IDs; R16 category/priority; T3 status; T4 reason; validated summary; masked chat summary; UTC timestamps; staff reply/internal note; refund ticket SKU/amount/original R9 reason; nullable `language`/`needs_human` values populated for every successful T6 triage.
2. **`refunds`** — internal PK; unique public `refund_id`; customer/order/SKU; normalized allowed R9 reason; Store-calculated integer amount; nullable unique ticket FK for staff-approved refunds; UTC creation time. Rows represent paid refunds only.

Use SQL `CHECK` constraints for closed value sets and lengths, a unique `(order_id, sku)` refund constraint, and two PostgreSQL partial unique indexes for active duplicate-ticket scopes. Use an FK from approved `refunds.ticket_id` to `tickets.ticket_id`. Do not add FKs to customer or order records that remain JSON/Store data. No separate notes table or refund-status enum is required by the brief; T7 repeat notes append to the ticket's internal note field.

Alembic owns the initial revision and future changes. Alembic's URL is loaded from configuration, never stored with credentials in `alembic.ini`, console output, or generated files. The migration must be idempotently applicable by migration revision state; tests apply it against disposable databases only.

## 4. Ticket and refund workflows

### Ticket create and handover

1. Feature 5 authenticates the customer and supplies the context-derived ID.
2. Existing handover detection and triage run; R19–R23 result is validated; category, priority, language, needs_human, summary, and owned/canonical order ID are passed through. T4 floor is applied. On triage exception, preserve the existing fallback ticket with null language/needs_human.
3. Repository normalizes the optional order ID only through existing project logic and applies T7 active-ticket lookup/unique indexes. Existing matches receive an internal note and return the same ticket. Otherwise one ticket is inserted with masked chat summary and UTC timestamps.
4. The existing tool/API response uses `ticket_id` and status; customer acknowledgement contains the T9 24-hour text. Customer ticket reads use a strict four-field projection and owner filter.
5. Log `escalated` and/or `ticket_created` using existing Phase 2 field names. No note, chat summary, or PII is copied into event fields except already masked bounded text where the base event contract requires it.

### Customer refund

1. Feature 5 verifies order ownership from authenticated context. Existing Store `check_refund` evaluates R7–R13. If false, return its reason and create no ticket/payment.
2. If the Store-calculated eligible amount is at most Rs 1,000, `Store.issue_refund` repeats the check and repository persists exactly one R14 refund in the same transaction, protected by `(order_id, sku)` uniqueness. Return the existing `refund_id`/amount contract.
3. If amount is above Rs 1,000, no `issue_refund`/refund-row call is made. Create/reuse a T4 high-minimum `refund_review` ticket with the validated SKU, amount and original R9 refund reason required by the technical contract.

### Staff approval/rejection

Approval re-reads the refund ticket, uses its original order/SKU/reason, calls existing Store issuance rules again, and inserts the paid row and resolves the ticket in one transaction. Stale ineligibility, an already-refunded item, an invalid ticket transition, or persistence failure rolls back; the result/log carries a safe reason without DB/provider details. Rejection stores the supplied reason in `staff_reply`, creates no refund row, and resolves only through the T3-valid transition. Staff HTTP authorization is enforced by the approved role session before any mutation runs.

## 5. API and CLI integration plan

Add `POST /api/staff/login` with `{username, password}` input and `{token, role: "staff"}` response. Use configured `STAFF_USERNAME`/`STAFF_PASSWORD`; invalid credentials return a fixed 401 response. If staff credentials are not configured, login returns a fixed service-unavailable response without exposing configuration. Require bearer staff role for existing `/chat`, `/approve`, `/approvals`, `/tickets`, `/refunds`, and `/logs/summary` routes. Customer `/api/*` routes keep their existing customer-session contract; a staff token does not grant customer access. Existing result shapes remain, except staff ticket responses include `language` and `needs_human`. Add only the technical source's staff CLI commands:

```text
uv run python -m copilot.cli staff tickets
uv run python -m copilot.cli staff ticket T-0001
uv run python -m copilot.cli staff reply T-0001 "Your rider is on the way"
uv run python -m copilot.cli staff status T-0001 resolved
uv run python -m copilot.cli staff approve T-0001
uv run python -m copilot.cli staff reject T-0001 "reason"
```

Staff CLI list order follows T11. `reply` sets `waiting_on_customer`; `status` only accepts `MOVES`; approval/rejection use the one shared ticket/refund workflow. Staff HTTP authorization runs in backend route handlers before agent, store, or repository operations execute.

## 6. File-level changes expected during implementation

| File | Planned role |
|---|---|
| `copilot/db.py` | SQLAlchemy `Base`, engine/session factory binding and deterministic session lifecycle; no environment credentials. |
| `copilot/models.py` | `Ticket` and `Refund` ORM table definitions and constraints. |
| `copilot/repositories.py` | Database operations, T7 uniqueness handling and transaction/unit-of-work support. |
| `copilot/tickets.py` | Public constants, `detect_handover`, persistent `TicketDesk`, and refund-ticket helpers matching TECH section 4. |
| `copilot/store.py` | Optional injected persistence seam for successful refund records, preserving existing eligibility code and Phase 1 result shapes. |
| `copilot/customer_agent.py` | Pass the T8 refund payload to the existing desk call; preserve exact eight tools, session ownership, triage and guardrails. |
| `copilot/api.py` | Compose injected persistent desk/repository, issue customer/staff role sessions, protect all staff routes, preserve Pydantic contracts, and return safe errors. |
| `copilot/cli.py` | Add required `staff` terminal subcommands backed by TicketDesk. |
| `alembic.ini`, `alembic/env.py`, `alembic/versions/` | Environment-backed Alembic configuration and initial schema migration, with no credential committed. |
| `tests/test_tickets.py`, existing Feature 5/API tests | RED/green behavior and regression coverage using database fakes. |
| `specs/06-tickets-refunds/{spec,plan,tasks}.md` | SDD status and implementation progress; never mark a criterion complete without a passing offline test. |

The exact split between `db.py` and `repositories.py` may be kept smaller if the required transaction and session behavior remains clear. Do not add a repository package or dependency unless the implementation proves it necessary.

## 7. Test strategy

- Add named RED tests from spec §8 before the corresponding code; use real rules only with fictional fixture data and injected fake triage/model responses. Verify normal unit-of-work commit and exception rollback through the shared session lifecycle, including no partial ticket/refund state.
- Unit/repository tests use an isolated SQLAlchemy SQLite in-memory engine only as an offline test double and do not configure application production code for SQLite.
- Block outbound sockets and patch `config.get_database_engine`, `get_model`, tracing, and log paths where relevant. Do not load a real `.env` or call OpenAI, Pinecone, Neon, or LangSmith.
- Add an opt-in `postgres`-marked integration set only for schema details SQLite cannot prove. It uses an explicitly supplied disposable local PostgreSQL `TEST_DATABASE_URL`, validates a local host, applies/drops only its own test schema, and never runs against Neon/cloud. It is excluded from standard offline `uv run pytest` unless invoked intentionally.
- Verify migration application, DB uniqueness/concurrent create handling, status transition persistence, and refund/ticket atomic rollback with that local integration target. Do not claim that SQLite unit tests prove PostgreSQL semantics.
- Run `uv run pytest` after each task and full suite at final verification; no live evaluation is in scope.

## 8. Sequential task outline

Detailed checkboxes and maps are in `tasks.md`. The sequence is: record approved extensions and preserve baseline; test-first DB/session and migration setup; models including T6 fields; repository CRUD; transitions; handover/T4–T6; T7 dedupe; Store refund persistence; T8 ticket/approval/rejection transactions; Feature 5 payload integration; T9/T10 privacy; T11 staff CLI; T12 safe logs/traces; T13 role login and route guards; disposable local PostgreSQL migration/integration verification and all-feature regression. No step starts until its prerequisite criteria and tests are understood.

## 9. Risks and decision gates

| Risk/gate | Control |
|---|---|
| Role sessions are in-memory like existing customer sessions. | Use random tokens and separate customer/staff role stores; tokens are revoked through the existing logout operation and do not survive process restart. No customer input can set a role. |
| Staff credentials may be absent in a local environment. | Staff login returns a fixed service-unavailable response; protected staff routes still return 401 for absent/invalid tokens and never disclose whether credentials are configured. |
| Triage may fail while T6 fields must be persisted. | Successful triage persists both values. Nullable columns are used only on the existing fallback path where triage raises and the ticket must still be retained. |
| Feature 5 omits refund ticket payload. | Add a narrowly scoped Feature 5 integration update so the existing technical `refund` field is filled; test its original reason and amount. |
| Payment + ticket update can diverge. | Share a SQLAlchemy unit-of-work and verify rollback under a local PostgreSQL integration test; never report paid unless both sides commit. |
| PostgreSQL partial indexes/locking differ from test SQLite. | Use opt-in local PostgreSQL integration checks; do not depend on SQLite for production. |
| Secrets may leak in SQLAlchemy/driver errors. | Convert persistence errors to fixed safe public messages; log only allowed event metadata; inspect logs/traces in tests. |
| Migration/app startup could connect at import time. | Keep engine creation lazy, sessions scoped, and migration execution explicit. |
| Existing Phase 1 contracts regress. | Retain Store signatures/results and run all existing Feature 1–5 tests after each relevant task. |

## 10. Manual verification boundary

Implementation-time offline tests must not connect to Neon or run migrations against it. The opt-in database integration test may target only an explicitly supplied disposable loopback PostgreSQL database. Live Neon migration and restart-persistence checks are left for the next user-authorized step. Staff HTTP routes require the configured staff role in the backend.
