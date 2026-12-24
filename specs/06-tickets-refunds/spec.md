# Spec: Phase 2 Feature 6 — Tickets and Refunds

- Feature: Phase 2 Feature 6 — Tickets, handover and staff desk
- Status: Feature 6 implementation complete; tasks 1–15 are verified offline, the migration was exercised against isolated SQLite, and no migration has been applied to Neon. The opt-in local PostgreSQL test was skipped because no loopback test database was configured.
- Sources: `CLIENT-BRIEF-PHASE-2.md` T1–T13, `TECH-REQUIREMENTS-PHASE-2.md` sections 2–6, `specs/phase2-setup/`, and `specs/05-customer-assistant/`

> The original Phase 2 client and technical documents remain unchanged. PostgreSQL/Neon and SQLAlchemy replace their SQLite persistence examples under the approved project stack.

## 1. Goal

Persist the existing customer ticket and refund workflows across process restarts, expose tickets only to their owning customer on customer routes, and give staff the required terminal workflow. Preserve the existing Store refund decisions, Feature 5 customer identity and triage behavior, Phase 1 contracts, and the exact T1–T13 business rules.

## 2. Existing functionality and boundaries

- `copilot/store.py` currently reads fictional orders/products and keeps tickets/refunds in per-instance in-memory lists. Its `check_refund`, `issue_refund`, `create_ticket`, `list_tickets`, and `list_refunds` contracts are defined by Phase 1 technical requirements. Refund decisions remain in plain Python Store code.
- `copilot/customer_agent.py` already injects a `desk` into its eight customer tools. `_create_customer_ticket` performs Feature 4 triage and applies the T4 priority floor. Customer order ownership is derived from authenticated customer context and `data/customers.json`.
- `copilot/api.py` already has customer-scoped `GET /api/tickets`, plus legacy staff/support routes `/tickets`, `/refunds`, and `/approve`. The first is backed by the injected desk; the latter currently read the in-memory Store or resume a Phase 1 agent interrupt.
- `copilot/cli.py` currently has chat, logs, triage, and knowledge-index commands; the Feature 6 `staff ...` terminal commands are not implemented.
- `copilot/config.py` already exposes a lazy SQLAlchemy engine factory for `DATABASE_URL` with `postgresql+psycopg://`. The project already declares SQLAlchemy 2.x, Alembic, Psycopg 3, FastAPI, and Pydantic.
- `copilot/tickets.py`, ORM models, repositories, Alembic configuration/revisions, and persistent TicketDesk/Refund persistence do not exist yet.

## 3. Rules in scope

- **T1 — Durable storage:** tickets and refunds survive process restart. Approved adaptation: use Neon PostgreSQL through the configured SQLAlchemy 2.x/Psycopg 3 engine and Alembic, instead of the source brief's SQLite file. Do not connect to Neon in automated tests.
- **T2 — Ticket record:** a ticket has public number `T-0001`, customer ID, optional order ID, R16 category and priority, status, reason, a 1–200 character summary, a PII-masked chat summary of at most 500 characters, created/updated timestamps, staff reply, and internal note. A refund ticket additionally retains SKU and amount. Preserve the source values; do not add categories, priorities, reasons, or refund thresholds.
- **T3 — Ticket status transitions:** `open` → `in_progress`, `waiting_on_customer`, or `resolved`; `in_progress` → `waiting_on_customer` or `resolved`; `waiting_on_customer` → `in_progress` or `resolved`; `resolved` → `closed` or `in_progress`; `closed` has no outgoing transition.
- **T4 — Handover reason and minimum priority:** `not_found`/normal; `asked_for_human`/normal; `refund_review`/high; `safety`/urgent; `legal`/high; `chat_flagged`/high; `tool_error`/normal.
- **T5 — Human request detection:** detect the listed phrases case-insensitively and despite extra whitespace: `human`, `real person`, `talk to someone`, `talk to a person`, `customer care`, `manager`, `agent se baat`, `insaan se baat`, `kisi se baat`, `banday se baat`.
- **T6 — Triage:** triage every new ticket using R19–R23, including category, priority, language, order ID, one-line summary, and `needs_human`; retain the higher of the T4 minimum and triaged priority.
- **T7 — Duplicate active handover:** a customer has at most one open ticket for an order, or per reason where there is no order. A repeated matching handover appends an internal note and returns the same public ticket number.
- **T8 — Customer refund:** check every R7–R13 rule against the customer's own order. Ineligible requests are refused and create neither a payment nor a ticket. Eligible amounts of Rs 1,000 or less are paid immediately under R14. Eligible amounts over Rs 1,000 are not paid and create a `refund_review` ticket. Staff approval rechecks all Store rules; a now-ineligible refund is not paid and reports the reason. Staff may reject with a reason.
- **T9 — Customer acknowledgement:** when a ticket is created, the customer reply includes its number, current status, and the promise that the team replies within 24 hours.
- **T10 — Customer ticket privacy:** a customer sees only their own ticket number, status, summary, and staff reply; never internal notes or another customer's ticket.
- **T11 — Staff terminal desk:** list active/open tickets with urgent first and then oldest first; view one ticket's details; reply (which sets status to `waiting_on_customer`); perform only T3 transitions; approve or reject a refund ticket with a reason, with Store revalidation before paying.
- **T12 — Events:** emit `ticket_created` (INFO: `ticket_id`, `reason`, `priority`), `ticket_updated` (INFO: `ticket_id`, `status`), `escalated` (INFO: `reason`, `ticket_id`), `refund_paid` (INFO: `refund_id`, `amount`), and `refund_ticket` (INFO: `ticket_id`, `amount`) in the established JSONL logging format. As required by Feature 5/A12, include the authenticated `customer_id` on customer events and never log session tokens or keys.
- **T13 — Role boundary:** customers can never approve refunds or change ticket status.

Related unchanged rules/contracts: R7–R18, R19–R23, R24–R29, L1–L8, G1–G18, A1–A12, T10 customer isolation, and the exact public names and result shapes in `TECH-REQUIREMENTS-PHASE-2.md` section 4. R16 values are the existing six categories (`order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other`) and four priorities (`low`, `normal`, `high`, `urgent`). The `REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk`, and refund helper contracts in technical section 4 remain the starting interface.

## 4. Data model and constraints

Use two SQLAlchemy ORM tables in the application schema. Customer/order/product master data remains in the existing supplied JSON/Store; these tables do not create replacement customer or order tables.

### `tickets`

| Column | Contract |
|---|---|
| `id` | Internal generated primary key; not exposed as the public ticket number. |
| `ticket_id` | Public unique ticket number formatted `T-0001`, `T-0002`, etc.; preserve the existing `ticket_id` API/tool key. |
| `customer_id` | Required customer identifier from authenticated `CustomerContext`/session. Indexed for ownership-scoped reads; no FK to JSON-only customer data. |
| `order_id` | Nullable canonical order ID. No FK to JSON-only orders. |
| `category`, `priority`, `status`, `reason` | Required strings constrained to R16 values, the exact T3 status set, and the T4 reason set. |
| `summary` | Required string with database and request validation for 1–200 characters. |
| `chat_summary` | Required or empty string, at most 500 characters; PII is masked before persistence. |
| `created_at`, `updated_at` | Time-zone-aware UTC timestamps; creation time is preserved and `updated_at` changes on each successful mutation. |
| `staff_reply`, `internal_note` | Nullable staff-only values; excluded from customer projection except `staff_reply`. |
| `refund_sku`, `refund_amount`, `refund_reason` | Nullable fields set for a refund-review ticket. Preserve SKU, requested integer Rs amount, and original R9 refund reason needed for staff revalidation. |
| `language` | T6 triage language for this ticket. Persisted from the triage result and included in staff detail responses; nullable only if triage fails and the required fallback creates the ticket. |
| `needs_human` | T6 triage Boolean for this ticket. Persisted from the triage result and included in staff detail responses; nullable only if triage fails and the required fallback creates the ticket. |

Constraints/indexes: unique public ticket number; check constraints for T2 summary/chat-summary lengths and allowed category/priority/status/reason values; refund-review payload consistency after the §9 contract decision. A PostgreSQL partial unique index enforces T7 across active tickets (`open`, `in_progress`, `waiting_on_customer`): `(customer_id, order_id)` when an order exists, and `(customer_id, reason)` when it does not. This active-status meaning follows the technical `open_tickets()` contract (not resolved or closed). Duplicate create races are resolved by re-reading the matching ticket and adding the required note, not by issuing a second ticket.

### `refunds`

| Column | Contract |
|---|---|
| `id` | Internal generated primary key. |
| `refund_id` | Public unique R14 identifier `RF-0001`, `RF-0002`, etc. |
| `customer_id`, `order_id`, `sku` | Customer and the exact order item line paid. |
| `reason` | The normalized allowed R9 refund reason used by Store. |
| `amount` | Integer Rs amount from the existing Store result; do not add a threshold or recompute the amount in the repository. |
| `ticket_id` | Nullable unique FK to `tickets.ticket_id`; populated for a successfully approved refund ticket, null for an automatically paid customer refund. |
| `created_at` | Time-zone-aware UTC payment-record creation time. |

The refund table stores completed payments only; pending/rejected approvals remain ticket records. No refund `status` enum is introduced because the client does not define one. A unique `(order_id, sku)` constraint enforces R13 across restarts and concurrent requests. The ticket FK is restrictive; no customer/order FK is added because those records are not relationally persisted in this feature.

### Migration and connection rules

`DATABASE_URL` is the only production database locator and must use the existing validated PostgreSQL/Psycopg scheme. The SQLAlchemy engine is lazy; sessions are created per operation/request/CLI action and closed deterministically. Alembic owns schema changes. Credentials are excluded from migrations, exception text, logs, traces, and API responses. No migration is run as part of this documentation task.

## 5. Acceptance criteria (Given / When / Then)

- **T1-a:** Given valid approved PostgreSQL settings, when the database factory is constructed, then it selects SQLAlchemy with Psycopg for the configured Neon `DATABASE_URL` without opening a connection or exposing the URL/credentials.
- **T1-b:** Given a disposable local PostgreSQL integration database and the Feature 6 Alembic revision, when migrations are applied and a fresh session/desk is constructed, then created tickets and paid refunds remain available after the first session is closed. The test never targets Neon.
- **T1-c:** Given a database unit-of-work fails after making a ticket/refund change, when its transaction exits with an error, then the session rolls back and no partial database state is visible to a new session.
- **T2-a:** Given a valid normal or refund ticket, when it is saved and fetched, then every T2 field is preserved, the public number has the required format, and refund tickets retain SKU and amount (plus the original refund reason required by T8).
- **T2-b:** Given invalid ticket summary length, R16 value, status, reason, oversized chat summary, or unmasked PII in the chat summary input, when it is created, then validation rejects or masks it before persistence and returns no partial ticket.
- **T2-c:** Given ORM metadata is built, when relational constraints are inspected, then a paid refund ticket can reference its ticket, `(order_id, sku)` is unique in paid refunds, and the PostgreSQL active-ticket indexes enforce T7's order/reason duplicate scopes.
- **T3-a:** Given any T3 source status and allowed destination, when staff changes status, then the transition succeeds and timestamps update.
- **T3-b:** Given a T3-forbidden transition, including every transition from `closed`, when staff changes status, then the operation returns the contract's safe failure and leaves persisted ticket data unchanged.
- **T4-a:** Given any T4 reason and a triage priority below its minimum, when the ticket is created, then the exact T4 minimum is retained; when triage priority is higher, the higher triage priority is retained.
- **T5-a:** Given each listed human-request phrase with mixed capitalization or repeated whitespace, when `detect_handover` runs, then it returns `asked_for_human`; unrelated text returns no human-request match.
- **T6-a:** Given triage succeeds for a new customer handover, when the ticket is created, then category, summary, canonical/owned order ID, priority, language, and `needs_human` are persisted from triage, with priority raised to the T4 floor when needed.
- **T6-b:** Given triage raises an error, when an otherwise valid handover is saved, then the ticket is still created with T4 defaults and `language`/`needs_human` are null; the failure does not discard the handover.
- **T7-a:** Given an active ticket for the same customer/order, when a second handover for that order is created, then the existing ticket receives an internal note and its same number/status is returned with `existing: true`.
- **T7-b:** Given no order ID, when the same customer/reason is handed over twice, then one active ticket is reused; another customer or another reason remains isolated according to T7.
- **T8-a:** Given an ineligible or foreign-order refund request, when customer refund handling runs, then Store's R7–R13 result is returned and no refund row, refund number, or refund-review ticket is created.
- **T8-b:** Given an eligible amount at or below Rs 1,000, when the customer requests it, then Store rechecks R7–R14, one paid refund is persisted, and a fresh Store/repository session sees the same refund with no duplicate item-line payment.
- **T8-c:** Given an eligible amount over Rs 1,000, when the customer requests it, then no paid refund row/number is created and one high-minimum `refund_review` ticket is persisted with the order, SKU, amount, and refund reason needed by staff.
- **T8-d:** Given a pending refund ticket whose item is still eligible, when staff approves it, then every Store rule is rerun and the refund record plus ticket resolution commit atomically; given the item is no longer eligible or a duplicate was paid, then no refund is recorded, the ticket is not falsely reported as paid, and the specific Store reason is returned/logged.
- **T8-e:** Given a pending refund ticket, when staff rejects it with a non-empty reason, then no refund is recorded, the reason is stored as staff reply, and the ticket resolves according to T3; invalid status transitions do not partially reject or pay.
- **T9-a:** Given customer handover creates or returns a ticket, when the API/agent reply is composed, then it contains the public ticket number, current status, and exact 24-hour team-response statement, including when a duplicate ticket is reused.
- **T10-a:** Given a valid customer token, when `GET /api/tickets` runs, then only that customer's rows and exactly the customer-visible fields (`ticket_id`, `status`, `summary`, `staff_reply`) are returned; internal notes, refund payloads, and other customers' tickets are absent.
- **T11-a:** Given active tickets of mixed priority and age, when staff lists tickets, then `open_tickets()` returns non-resolved/non-closed records urgent first and oldest first within priority; opening one returns all staff details.
- **T11-b:** Given a valid staff reply or T3 status request, when the terminal command runs, then the reply sets `waiting_on_customer` or the requested allowed transition is applied; invalid transitions return a clear failure and do not mutate data.
- **T11-c:** Given a refund-review ticket, when staff approves or rejects it using the terminal contract, then the T8 recheck/rollback or rejection-with-reason behavior is applied and logged.
- **T12-a:** Given ticket creation/reuse, escalation, status/reply update, auto-payment, refund ticket, approval, or rejection events occur, when logs are written, then required T12 event names and technical section 6 fields/levels are preserved, customer ID is included where applicable, and no token, secret, unmasked PII, raw DB error, or refund note leaks.
- **T13-a:** Given a missing or invalid bearer token, when a staff-only HTTP operation is requested, then the backend returns HTTP 401 without running the operation; given a valid customer token, then it returns HTTP 403 and the operation remains untouched.
- **T13-b:** Given customer routes and API schemas are inspected, when Feature 6 is integrated, then no customer endpoint or customer tool accepts an approval decision or status mutation input.
- **T13-c:** Given server-configured staff credentials, when `POST /api/staff/login` receives matching credentials, then it issues an unpredictable bearer session with the staff role; invalid credentials return the same HTTP 401 response, and customers cannot choose a role or elevate their own session.
- **T13-d:** Given each existing staff-only route (`POST /chat`, `POST /approve`, `GET /approvals`, `GET /tickets`, `GET /refunds`, `GET /logs/summary`), when the caller has a staff token, then the existing operation is allowed; missing/invalid tokens get 401 and customer tokens get 403.
- **T13-e (approved role extension):** Given staff credentials are not configured, when staff login is attempted, then the API returns a safe HTTP 503 response; given only one credential is configured, when configuration is loaded, then it raises a generic pair-required error without echoing values; given a valid staff token, when it is used on a customer-only route, then it is not treated as a customer session and returns HTTP 403.

## 6. API and command contracts

Feature 6 adds only the staff login endpoint required by the approved T13 role extension. It preserves other existing endpoint names and result shapes, with staff authorization applied to the routes listed below:

| Surface | Contract/source | Feature 6 behavior |
|---|---|---|
| `GET /api/tickets` | Feature 5 authenticated customer route | Read `TicketDesk.for_customer(session_customer_id)` and project only `ticket_id`, `status`, `summary`, `staff_reply`. |
| `POST /api/chat` | Feature 5 authenticated customer route | Existing customer tools create/reuse tickets and invoke eligible customer refund behavior; response retains `chat_id`, reply, sources, and optional ticket projection. |
| `GET /tickets`, `GET /refunds` | Existing Phase 1/Bonus API routes | Preserve route/result shape, serve persisted records, and require a staff role. Ticket staff responses include T6 `language` and `needs_human`. |
| `POST /chat`, `POST /approve`, `GET /approvals`, `GET /logs/summary` | Existing Phase 1/Bonus staff routes | Preserve existing behavior behind a staff role. `/approve` remains the Phase 1 agent-interrupt operation, distinct from T11 refund-ticket approval. |
| `POST /api/staff/login` | Approved T13 role extension | Accept server-configured staff username/password and return a random opaque bearer token with role `staff`; no credentials are returned or logged. |
| Staff terminal | Exact source commands below | Operate on the persistent desk; no new customer-facing route. |

Required terminal commands from the technical source remain:

```text
uv run python -m copilot.cli staff tickets
uv run python -m copilot.cli staff ticket T-0001
uv run python -m copilot.cli staff reply T-0001 "Your rider is on the way"
uv run python -m copilot.cli staff status T-0001 resolved
uv run python -m copilot.cli staff approve T-0001
uv run python -m copilot.cli staff reject T-0001 "reason"
```

Preserve section 4 function names/results (`REASONS`, `STATUSES`, `MOVES`, `detect_handover`, `TicketDesk.create/get/for_customer/open_tickets/set_status/reply/add_note`, `approve_refund_ticket`, `reject_refund_ticket`) and Phase 1 Store public results. Adapt storage constructor/session injection as required for PostgreSQL. Extend `TicketDesk.create` additively with optional `language` and `needs_human` arguments from triage; a refund ticket must carry the `refund={"sku", "amount", "refund_reason"}` payload defined by the technical contract.

## 7. Test plan summary

Plan at least 20 deterministic named tests, one or more for each acceptance criterion. Unit/repository tests use SQLAlchemy with an isolated in-memory SQLite fixture only as a test double, injected fake Store/model/desk seams, `tmp_path` logs, and blocked network access. Production code and configuration remain PostgreSQL-only; no Qdrant, Neon, OpenAI, Pinecone, or LangSmith call is made. Because SQLite does not prove PostgreSQL migration/locking/index semantics, add an explicitly opt-in PostgreSQL integration marker using a disposable **local** PostgreSQL `TEST_DATABASE_URL`; it is excluded from default `uv run pytest`, must reject Neon/cloud hosts, and is never needed for routine tests. Exercise Alembic upgrade and persistence in that opt-in run. Do not add a new testing dependency solely for this feature.

## 8. Acceptance-to-test mapping

| Criterion | Test |
|---|---|
| T1-a | `test_T1a_neon_engine_configuration_is_lazy_and_credential_safe` |
| T1-b | `test_T1b_local_postgres_migration_persists_records_across_sessions` (opt-in local PostgreSQL integration) |
| T1-c | `test_T1c_database_unit_of_work_rolls_back_after_exception` |
| T2-a | `test_T2a_ticket_and_refund_ticket_preserve_required_fields` |
| T2-b | `test_T2b_ticket_constraints_validate_fields_and_mask_chat_summary` |
| T2-c | `test_T2c_refund_ticket_relationship_and_duplicate_line_constraints_are_defined` |
| T3-a | `test_T3a_every_allowed_status_transition_succeeds` |
| T3-b | `test_T3b_forbidden_transitions_and_closed_status_are_unchanged` |
| T4-a | `test_T4a_ticket_reason_floor_and_higher_triage_priority_are_kept` |
| T5-a | `test_T5a_handover_phrases_ignore_case_and_extra_whitespace` |
| T6-a | `test_T6a_customer_ticket_creation_uses_r19_r23_triage_contract`, `test_T6a_staff_ticket_response_includes_persisted_triage_fields` |
| T6-b | `test_T6b_triage_failure_keeps_ticket_with_nullable_triage_fields` |
| T7-a | `test_T7a_duplicate_order_handover_adds_note_and_reuses_ticket` |
| T7-b | `test_T7b_no_order_deduplication_is_customer_and_reason_scoped` |
| T8-a | `test_T8a_ineligible_or_foreign_refund_creates_no_record_or_ticket` |
| T8-b | `test_T8b_eligible_refund_at_or_below_1000_persists_once` |
| T8-c | `test_T8c_eligible_refund_over_1000_creates_ticket_without_payment` |
| T8-d | `test_T8d_approval_rechecks_store_rules_and_rolls_back_stale_refund`, `test_T8d_eligible_refund_approval_persists_payment_and_resolves_ticket` |
| T8-e | `test_T8e_rejection_records_reason_without_payment` |
| T9-a | `test_T9a_customer_reply_contains_ticket_number_status_and_24_hour_text` |
| T10-a | `test_T10a_customer_ticket_projection_is_scoped_and_hides_internal_fields`, `test_T10b_customer_tickets_endpoint_returns_only_the_desk_projection` |
| T11-a | `test_T11a_staff_queue_orders_active_tickets_by_urgency_then_age` |
| T11-b | `test_T11b_staff_detail_reply_and_status_commands_follow_t3` |
| T11-c | `test_T11c_staff_refund_commands_use_approval_and_rejection_workflows` |
| T12-a | `test_T12a_ticket_refund_and_escalation_logs_keep_safe_contract`, `test_T12b_staff_status_change_writes_ticket_updated_event`, `test_T12c_refund_trace_payload_redacts_personal_data_and_internal_note`, `test_T12d_staff_refund_decision_logs_redact_rejection_pii` |
| T13-a | `test_T13a_customer_or_anonymous_request_cannot_approve_or_change_status` |
| T13-b | `test_T13b_customer_api_and_tools_have_no_staff_mutation_contract` |
| T13-c | `test_T13c_staff_login_issues_staff_role_token_without_exposing_credentials` |
| T13-d | `test_T13d_all_staff_routes_require_staff_role` |
| T13-e | `test_T13e_staff_token_does_not_grant_customer_access_or_expose_missing_config` |

## 9. Gaps and conflicts to resolve before implementation

| Requirement/source gap | Evidence | Handling in this SDD |
|---|---|---|
| Approved database substitution | Client T1 and technical section 3/4 specify SQLite, while setup and AGENTS approve Neon PostgreSQL, SQLAlchemy 2.x, Alembic, Psycopg 3. | Use PostgreSQL/Neon in production, retain client documents unchanged, and adapt only persistence constructors/configuration. |
| T6 fields vs original ticket schema/interface | Original T2 and technical `TicketDesk.create(...)` omit `language` and `needs_human`, though T6 requires both triage outputs. | Approved extension: persist both on Ticket records and include them in staff ticket details. On triage failure only, leave both nullable while preserving the existing fallback ticket behavior. |
| Refund-ticket payload is not passed by current Feature 5 | Technical `TicketDesk.create(..., refund=None)` defines `refund={"sku", "amount", "refund_reason"}`. Current `request_refund` creates a `refund_review` ticket without `refund`, so staff cannot re-run Store rules from persisted ticket data. | Feature 6 integration must update the Feature 5 refund-ticket call to pass the already validated SKU, amount, and original R9 reason. No amount/category/eligibility rule changes. |
| Atomic paid-refund + ticket resolution | T11 requires revalidation and resolution, T1 requires persistence, while the technical helper describes `store.issue_refund` then ticket resolution without a shared SQL transaction contract. | Use one repository unit-of-work/SQLAlchemy transaction for inserting the successful refund and resolving its ticket; preserve Store as the eligibility authority. If the existing Store signature needs an additive transaction seam, document it before code and retain old calls/results. |
| Staff authorization mechanism | Original T13 prohibits customer approval/status changes; the old API has unauthenticated staff/support routes. | Approved extension: server-configured `STAFF_USERNAME` and `STAFF_PASSWORD`, a staff login endpoint issuing opaque bearer tokens, 401 for missing/invalid authentication, and 403 for a valid customer token lacking staff permission. Require staff role for `/chat`, `/approve`, `/approvals`, `/tickets`, `/refunds`, and `/logs/summary`. Credentials remain backend-only. |
| Customer ticket key | Client uses “number”; technical and existing Feature 5 contracts use `ticket_id`. | Keep the existing public `ticket_id` key and formatted `T-0001` value; no response shape change. |
| Refund status | No refund status values are defined; only paid refunds are records and pending reviews are tickets. | Persist completed payments only; do not add a status enum or fabricate refund statuses. |

## 10. Exclusions

- JWT and authentication behavior beyond the approved customer/staff role extension.
- New refund thresholds, eligibility rules, ticket reasons/categories/priorities/statuses, response fields, or database-backed customer/order/product records.
- Frontend/Feature 7 changes, Feature 8 work, RAG changes, live Neon setup/migrations, real payment integration, SMS/email, or edits to supplied data/evaluation files.
- Any schema creation, Alembic execution, or external service connection during SDD work.
