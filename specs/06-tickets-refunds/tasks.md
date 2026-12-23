# Tasks: Phase 2 Feature 6 — Tickets and Refunds

- Spec: `specs/06-tickets-refunds/spec.md`
- Plan: `specs/06-tickets-refunds/plan.md`
- Status: Planning complete; implementation and tests have not started

> Run tasks sequentially. For each task, add/run its named RED test(s) before implementation, change only the matching behavior, run the focused tests and `uv run pytest`, verify the acceptance criteria, update this checklist, inspect the diff/status, and commit that task separately when implementation is authorized. Use fakes/offline databases for the normal suite. Do not run migrations against Neon.

## Sequential implementation checklist

- [ ] **1. Confirm Feature 6 contract decisions and preserve baseline.** Re-read T1–T13 and current Feature 5/Phase 1 public contracts; record baseline tests/files and supplied-data status. Resolve or obtain direction for (a) whether T6 `language`/`needs_human` must be persisted/exposed, and (b) the staff authorization boundary for existing `/approve`, `/tickets`, and `/refunds` HTTP operations. Do not guess credentials, role behavior, or response codes. | Criteria: T6-a, T13-a/b, compatibility | Files: specs, existing route/contract inventory | Gate: implementation of unresolved T6 fields and public staff mutations cannot pass this task without the decision.
- [ ] **2. Add RED database/configuration tests.** Add named offline tests for a lazy PostgreSQL/Psycopg engine, session lifecycle, secret-safe configuration, and an opt-in local-only PostgreSQL migration test marker. Keep default tests network-free and ensure the integration target rejects cloud/Neon hosts. | Criteria: T1-a/b | Tests: `test_T1a_neon_engine_configuration_is_lazy_and_credential_safe`, `test_T1b_local_postgres_migration_persists_records_across_sessions` | Files: `tests/test_tickets.py`, test configuration
- [ ] **3. Implement database/session and Alembic foundation.** Add the SQLAlchemy Base/session factory and env-backed Alembic setup; generate an initial revision only after model task 4. Engine creation remains lazy; no credentials are embedded in migration config. Verify configuration tests and Phase 1 regression. | Criteria: T1-a | Files: `copilot/db.py`, `alembic.ini`, `alembic/env.py`
- [ ] **4. Add RED model/schema tests and implement ORM models plus initial revision.** Define the approved Ticket/Refund fields, value/length constraints, FK, refund-line uniqueness, active-ticket partial indexes, time fields, and refund-review payload rule. Resolve the T6 field decision before adding fields. Verify migration SQL and in-memory model behavior. | Criteria: T2-a/b, T7-a/b, T8-b/c, T1-b | Tests: `test_T2a_ticket_and_refund_ticket_preserve_required_fields`, `test_T2b_ticket_constraints_validate_fields_and_mask_chat_summary` | Files: `copilot/models.py`, `alembic/versions/`, tests
- [ ] **5. Add RED repository CRUD/projection tests and implement repositories/TicketDesk core.** Implement generated public numbers, create/get, owner-scoped projection, open queue query, safe session close/rollback, and list/refund reads using the existing technical names/results. | Criteria: T2-a, T10-a, T11-a | Tests: `test_T2a_ticket_and_refund_ticket_preserve_required_fields`, `test_T10a_customer_ticket_projection_is_scoped_and_hides_internal_fields`, `test_T11a_staff_queue_orders_active_tickets_by_urgency_then_age` | Files: `copilot/repositories.py`, `copilot/tickets.py`
- [ ] **6. Add RED status-transition tests and implement T3 state changes.** Use the exact `STATUSES`/`MOVES` graph. Reject forbidden transitions without partial updates; update UTC timestamp only on successful changes. | Criteria: T3-a/b | Tests: `test_T3a_every_allowed_status_transition_succeeds`, `test_T3b_forbidden_transitions_and_closed_status_are_unchanged` | Files: `copilot/tickets.py`, `copilot/repositories.py`
- [ ] **7. Add RED handover/triage tests and integrate T4–T6.** Preserve `REASONS` defaults and `detect_handover` phrase behavior; reuse `triage_message`, R19–R23 output and Feature 5 priority floor/order ownership behavior. Preserve fallback behavior on triage failure. Do not add unapproved category/reason/priority rules. | Criteria: T4-a, T5-a, T6-a | Tests: `test_T4a_ticket_reason_floor_and_higher_triage_priority_are_kept`, `test_T5a_handover_phrases_ignore_case_and_extra_whitespace`, `test_T6a_customer_ticket_creation_uses_r19_r23_triage_contract` | Files: `copilot/tickets.py`, `copilot/customer_agent.py`, tests
- [ ] **8. Add RED duplicate-ticket tests and implement T7 safely under concurrency.** Use the active-ticket scope specified by T7; add an internal note to an existing record and return the same ID; handle PostgreSQL uniqueness races by rereading the winner. No duplicate ticket is committed. | Criteria: T7-a/b | Tests: `test_T7a_duplicate_order_handover_adds_note_and_reuses_ticket`, `test_T7b_no_order_deduplication_is_customer_and_reason_scoped` | Files: `copilot/repositories.py`, `copilot/tickets.py`
- [ ] **9. Add RED Store refund persistence tests and integrate paid refunds.** Keep Store's R7–R14 Python rules authoritative. Persist only successful `issue_refund` results; check the durable R13 `(order_id, sku)` record before issuing; preserve Phase 1 return shapes and the no-repository in-memory path used by existing tests. | Criteria: T8-a/b | Tests: `test_T8a_ineligible_or_foreign_refund_creates_no_record_or_ticket`, `test_T8b_eligible_refund_at_or_below_1000_persists_once` | Files: `copilot/store.py`, `copilot/repositories.py`
- [ ] **10. Add RED over-limit/approval/rejection tests and implement T8 transaction flow.** Persist large requests as refund tickets only, carrying SKU/amount/original refund reason. Recheck through Store at approval, atomically insert paid refund and resolve ticket, and roll back stale/duplicate/invalid operations. Rejection persists the staff reason and creates no refund. | Criteria: T8-c/d/e | Tests: `test_T8c_eligible_refund_over_1000_creates_ticket_without_payment`, `test_T8d_approval_rechecks_store_rules_and_rolls_back_stale_refund`, `test_T8e_rejection_records_reason_without_payment` | Files: `copilot/tickets.py`, `copilot/repositories.py`, `copilot/store.py`
- [ ] **11. Add RED Feature 5/API acknowledgement and privacy tests; integrate T9/T10.** Ensure Feature 5 supplies `refund={"sku", "amount", "refund_reason"}` for large refund tickets; preserve the eight-tool set, customer context, Pydantic response contract, masked summaries, owner filter, and 24-hour reply text. | Criteria: T8-c, T9-a, T10-a | Tests: `test_T9a_customer_reply_contains_ticket_number_status_and_24_hour_text`, `test_T10a_customer_ticket_projection_is_scoped_and_hides_internal_fields` | Files: `copilot/customer_agent.py`, `copilot/api.py`, tests
- [ ] **12. Add RED staff terminal tests and implement T11 commands.** Add the six documented `staff` subcommands; list urgent then oldest active tickets, show detail, reply into `waiting_on_customer`, apply only T3 status moves, and use the shared refund workflow. Do not add HTTP endpoints. | Criteria: T11-a/b/c | Tests: `test_T11a_staff_queue_orders_active_tickets_by_urgency_then_age`, `test_T11b_staff_detail_reply_and_status_commands_follow_t3`, `test_T11c_staff_refund_commands_use_approval_and_rejection_workflows` | Files: `copilot/cli.py`, `copilot/tickets.py`
- [ ] **13. Add RED privacy/logging tests and wire T12.** Emit exact new event names and required technical section 6 fields/levels. Keep customer ID from authenticated context where applicable and exclude unmasked PII, internal notes, credentials, DB URLs, and raw exceptions from logs/traces/API errors. | Criteria: T12-a, A12, L1–L8, G18 | Test: `test_T12a_ticket_refund_and_escalation_logs_keep_safe_contract` | Files: `copilot/tickets.py`, `copilot/customer_agent.py`, `copilot/api.py`, tests
- [ ] **14. Resolve and enforce T13 staff authorization.** Only after the explicit staff boundary is supplied, add tests for the approved credential/context and denial behavior; ensure customer bearer tokens and anonymous callers cannot approve or mutate statuses, and customer routes/tools accept no staff controls. Keep CLI support consistent with the decision. | Criteria: T13-a/b | Tests: `test_T13a_customer_or_anonymous_request_cannot_approve_or_change_status`, `test_T13b_customer_api_and_tools_have_no_staff_mutation_contract` | Files: `copilot/api.py`, related tests/spec | Gate: no new password, token, role, status code, or terminal-only exception may be invented.
- [ ] **15. Verify PostgreSQL/migration behavior and full regression.** Run the opt-in disposable-local-PostgreSQL migration, persistence, uniqueness/concurrency, and rollback tests; then run standard offline `uv run pytest`, verify all T1–T13 mapping/tests and Feature 1–5 regressions, inspect logs/secrets and supplied data, review Git diff/status, and record only passing criteria. | Criteria: T1-b, all T1–T13 | Test: `test_T1b_local_postgres_migration_persists_records_across_sessions` plus all Feature 6 and prior-feature tests | Files: all implementation/test files and this checklist

## Criterion-to-task and test map

| Criterion | Task(s) | Named test |
|---|---:|---|
| T1-a | 2–3 | `test_T1a_neon_engine_configuration_is_lazy_and_credential_safe` |
| T1-b | 2, 4, 15 | `test_T1b_local_postgres_migration_persists_records_across_sessions` |
| T2-a | 4–5 | `test_T2a_ticket_and_refund_ticket_preserve_required_fields` |
| T2-b | 4 | `test_T2b_ticket_constraints_validate_fields_and_mask_chat_summary` |
| T3-a | 6 | `test_T3a_every_allowed_status_transition_succeeds` |
| T3-b | 6 | `test_T3b_forbidden_transitions_and_closed_status_are_unchanged` |
| T4-a | 7 | `test_T4a_ticket_reason_floor_and_higher_triage_priority_are_kept` |
| T5-a | 7 | `test_T5a_handover_phrases_ignore_case_and_extra_whitespace` |
| T6-a | 1, 7 | `test_T6a_customer_ticket_creation_uses_r19_r23_triage_contract` |
| T7-a | 4, 8 | `test_T7a_duplicate_order_handover_adds_note_and_reuses_ticket` |
| T7-b | 4, 8 | `test_T7b_no_order_deduplication_is_customer_and_reason_scoped` |
| T8-a | 9 | `test_T8a_ineligible_or_foreign_refund_creates_no_record_or_ticket` |
| T8-b | 9 | `test_T8b_eligible_refund_at_or_below_1000_persists_once` |
| T8-c | 10–11 | `test_T8c_eligible_refund_over_1000_creates_ticket_without_payment` |
| T8-d | 10 | `test_T8d_approval_rechecks_store_rules_and_rolls_back_stale_refund` |
| T8-e | 10 | `test_T8e_rejection_records_reason_without_payment` |
| T9-a | 11 | `test_T9a_customer_reply_contains_ticket_number_status_and_24_hour_text` |
| T10-a | 5, 11 | `test_T10a_customer_ticket_projection_is_scoped_and_hides_internal_fields` |
| T11-a | 5, 12 | `test_T11a_staff_queue_orders_active_tickets_by_urgency_then_age` |
| T11-b | 6, 12 | `test_T11b_staff_detail_reply_and_status_commands_follow_t3` |
| T11-c | 10, 12 | `test_T11c_staff_refund_commands_use_approval_and_rejection_workflows` |
| T12-a | 13 | `test_T12a_ticket_refund_and_escalation_logs_keep_safe_contract` |
| T13-a | 1, 14 | `test_T13a_customer_or_anonymous_request_cannot_approve_or_change_status` |
| T13-b | 11, 14 | `test_T13b_customer_api_and_tools_have_no_staff_mutation_contract` |

## Completion record

No Feature 6 implementation task is complete. This documentation task creates no Python tests, ORM tables, migrations, configuration changes, database connections, or application code. Update status only after each future criterion has a passing test; mark the feature complete only after task 15 and resolution of the T6/T13 gates.
