# Plan: Backend API

- Spec: `specs/05-backend/spec.md`
- Status: Existing five contracts preserved; CORS and pending approvals verified with offline tests

## 1. Approach

Keep a thin FastAPI layer over the existing agent and store. Keep model creation in `copilot.config.get_model()`. Construct one `Store` and one checkpointer-backed agent per app instance; inject `FakeChatModel` into the app factory in tests. Keep all business decisions in the existing store and agent middleware. Use Pydantic request/response models and FastAPI `TestClient` for offline endpoint tests. Add explicit CORS and a read-only queue projection over existing pending-interrupt state; do not create a second approval lifecycle.

## 2. Proposed architecture

1. Add `copilot/api.py` with a `create_app(model=None, data_dir="data", log_path="logs/copilot.jsonl")` factory and a Uvicorn import target `copilot.api:app`. A module-level app factory call must not call the model or make a network request at import time. In production, resolve the configured model through `get_model()` at app startup; in tests, use the explicitly supplied fake.
2. Store app-owned `Store`, agent, log path, and any pending per-call approval lookup in `app.state`. A new app instance gets new store/checkpointer state. Do not add globals holding customer, ticket, refund, or chat data.
3. Define Pydantic models for the specified request and response fields. `/chat` and `/approve` share one response union/shape: completed reply or one pending approval summary. Define typed ticket, refund, and eight-counter log-summary responses from the existing contracts.
4. `POST /chat` calls the existing agent with the provided thread ID, returns the final safe assistant reply, or projects the first pending HITL interrupt into a masked approval response. It does not call store methods directly for chat business actions.
5. `POST /approve` validates an active pending refund interrupt for the supplied thread. Use LangChain 1.7.1’s supported `interrupt_mode="per_call"` for API decisions so a single request resolves one action. Resume with `Command(resume={interrupt_id: decision})`; pass a rejection reason as the decision message and record the staff decision through the existing `log_event` contract. If another per-call interrupt remains, return its details instead of treating it as completed.
6. Preserve the existing console agent’s public `build_agent` signature. If an API per-call builder is needed, factor shared tool/prompt/middleware construction behind a private helper and keep the public signature unchanged. Regression-test existing batched CLI approvals and logging; do not duplicate store tools or policy logic.
7. `GET /tickets` and `/refunds` serialize `Store.list_tickets()` and `Store.list_refunds()` only. Apply `mask_pii` to ticket summaries before serialization. `GET /logs/summary` returns `summarize_logs(log_path)` without introducing log event types.
8. Add `GET /approvals` to project pending thread/interrupt records for this app instance without invoking the agent or changing state. Keep queue data app-local and remove items only as `/approve` resumes them.
9. Configure CORS using comma-separated `FRONTEND_ALLOWED_ORIGINS`; default to `http://localhost:3000,http://127.0.0.1:3000`, allow GET/POST and Content-Type, disable credentials, and reject wildcard configuration.
10. Keep endpoint functions synchronous if using the synchronous LangGraph agent invocation; FastAPI will run standard `def` routes in its worker pool. Do not add background jobs or persistent storage.

## 3. Dependency plan

- Runtime: `uv add fastapi uvicorn`.
- Test client: `uv add --dev httpx` (existing `pytest` remains the test runner).
- After dependency changes, run `uv sync` and the existing full `uv run pytest` suite before adding API behavior.
- Do not add ORM, database, authentication, serialization, or HTTP dependencies beyond these.

## 4. Sequential implementation and TDD order

1. Install the three required packages and verify `uv sync` plus the existing regression suite.
2. Add the RED API test file with fake-model app factory, request validation, normal chat, thread memory/isolation, approval/rejection, collection endpoints, and log summary cases.
3. Implement the app factory, lazy configured-model creation, app-scoped store/agent/checkpointer, and Pydantic contracts.
4. Implement `POST /chat` normal completion and preserve `thread_id`; test exact reply and response validation.
5. Implement API per-call HITL construction and pending approval projection; test that no refund executes before approval.
6. Implement `POST /approve` per-interrupt approve/reject resume, per-action decisions, safe 409 handling, and existing-format approval logging.
7. Implement `GET /tickets`, `GET /refunds`, and `GET /logs/summary`, using existing store/log methods and PII masking.
8. Add cross-cutting HTTP tests for malformed payloads, guardrail behavior, PII masking, multiple pending refunds, and state isolation; fix implementation defects without relaxing assertions.
9. Add and pass offline acceptance tests for `/approvals` and allowed/disallowed CORS preflights before implementing the backend changes.
10. Run the full suite, verify all existing feature tests and the new API tests, update this task file, review `git diff`/`git status`, and record manual commands.

## 5. Acceptance-to-test map

| Criterion | Test | Primary files |
|---|---|---|
| API-01 | `test_API01_app_factory_uses_injected_fake_and_isolates_state` | `copilot/api.py`, `tests/test_api.py` |
| API-02 | `test_API02_post_chat_returns_typed_reply` | `copilot/api.py`, `tests/test_api.py` |
| API-03 | `test_API03_chat_memory_is_scoped_by_thread_id` | `copilot/api.py`, `tests/test_api.py` |
| API-04 | `test_API04_chat_returns_refund_approval_without_payment` | `copilot/api.py`, `tests/test_api.py` |
| API-05 | `test_API05_reject_resumes_thread_without_refund_and_logs_reason` | `copilot/api.py`, `tests/test_api.py` |
| API-06 | `test_API06_approve_resumes_agent_and_store_rechecks_refund` | `copilot/api.py`, `tests/test_api.py` |
| API-07 | `test_API07_each_pending_refund_requires_its_own_approval` | `copilot/api.py`, `copilot/agent.py`, `tests/test_api.py` |
| API-08 | `test_API08_get_tickets_returns_masked_store_records` | `copilot/api.py`, `tests/test_api.py` |
| API-09 | `test_API09_get_refunds_returns_store_records` | `copilot/api.py`, `tests/test_api.py` |
| API-10 | `test_API10_get_log_summary_returns_exact_counters` | `copilot/api.py`, `tests/test_api.py` |
| API-11 | `test_API11_invalid_requests_and_missing_approval_are_rejected_safely` | `copilot/api.py`, `tests/test_api.py` |
| API-12 | `test_API12_guardrails_and_privacy_are_preserved_over_http` | `copilot/api.py`, `tests/test_api.py` |
| API-13 | `test_API13_get_approvals_lists_current_pending_interrupts_without_mutation` | `copilot/api.py`, `tests/test_api.py` |
| API-14 | `test_API14_cors_allows_only_configured_frontend_origins` | `copilot/api.py`, `tests/test_api.py` |

## 6. Risks and verification

- LangChain 1.7.1 supports `HumanInTheLoopMiddleware(interrupt_mode="per_call")`; each interrupt has an ID and resumes with a decision keyed by that ID. API approval tests must use this exact installed behavior and ensure one HTTP approval cannot resolve multiple refund calls.
- Existing approval middleware currently uses batched mode. Any API-specific mode must share the existing tool list, system prompt, store, checkpointer semantics, logging schema, and security middleware; retain Feature 2 console behavior.
- Never use fake-model test fixtures with `config.get_model()` left live. The factory must accept a fake model and the TestClient suite must block/avoid network access.
- Do not copy raw message or approval data into custom response/log fields without existing PII masking.
- No live OpenAI calls or production server launch are part of automated tests.
