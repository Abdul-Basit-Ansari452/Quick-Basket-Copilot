# Spec: Backend API

- Feature: Phase 1 Bonus 3 — Backend API using FastAPI
- Status: Existing five routes implemented; CORS and read-only pending-approval projection specified for frontend integration, pending verification

## 1. Goal

Expose the existing QuickBasket support agent, in-memory ticket/refund state, pending approval queue, and log summary through the five requested HTTP endpoints plus one read-only approval queue endpoint needed by the staff panel. Keep conversation memory tied to `thread_id`; keep `issue_refund` behind staff approval; and preserve the current tools, store decisions, guardrails, privacy masking, and log format.

## 2. Scope and boundaries

- The API is for QuickBasket staff. Refund decisions remain staff operations.
- Preserve these five endpoint contracts: `POST /chat`, `POST /approve`, `GET /tickets`, `GET /refunds`, and `GET /logs/summary`. Add only `GET /approvals` as a read-only projection of the app instance's existing pending HITL interrupts for the staff panel.
- One FastAPI application instance owns one `Store` and one agent/checkpointer instance. Agent and store state are not module-level data shared between app instances.
- Request and response payloads use Pydantic models. Existing `Store`, `build_agent`, `get_model`, `log_event`, `summarize_logs`, and safety masking are reused.
- Automated tests use `fastapi.testclient.TestClient`, HTTPX, and `FakeChatModel`; no tests call OpenAI or another external service.
- This feature adds no authentication, login, JWT, RBAC, database, frontend, RAG, Pinecone, Neon, or additional endpoints.

## 3. API contracts

### `POST /chat`

Request body:

```json
{"thread_id": "staff-chat-1", "message": "Where is order QB-1005?"}
```

The API passes `thread_id` as the LangGraph configurable thread ID. A completed turn returns a typed response with `thread_id`, `status: "completed"`, `reply`, and `approval: null`. A turn paused at a refund approval returns `status: "approval_required"`, `reply: null`, and one `approval` object containing the pending interrupt ID, tool name, masked tool arguments, and approval description. The refund tool must not run before approval.

### `POST /approve`

Request body:

```json
{"thread_id": "staff-chat-1", "decision": "reject", "reason": "Customer withdrew the request"}
```

`decision` is `approve` or `reject`. The endpoint resumes that thread’s pending refund interrupt. A successful resume returns the same response shape as `/chat`: either the completed agent reply or the next approval request if another refund call is still pending. The staff decision and reason are recorded with the existing `approval` event contract. A decision never directly calls `Store.issue_refund`; resuming the existing HITL-protected agent is the only path to the tool.

The API agent uses LangChain HITL `per_call` mode so one request decides one refund action. For an approval, the LangGraph resume payload contains the `approve` decision; the required reason is recorded by the API. For a rejection, the reason is passed as the HITL decision message and logged. When multiple refund actions are waiting, each must receive its own `/approve` request.

### `GET /tickets`

Returns the current app instance’s `Store.list_tickets()` records using a Pydantic response model. Ticket summaries are passed through existing PII masking before serialization. The endpoint creates no tickets.

### `GET /refunds`

Returns the current app instance’s `Store.list_refunds()` records using a Pydantic response model. The endpoint issues no refunds.

### `GET /logs/summary`

Returns the exact eight counters from `summarize_logs()` without changing the JSONL event format.

### `GET /approvals`

Returns an array of pending refund interrupts currently tracked by this FastAPI app instance. Each item has `thread_id` and `approval`, where `approval` uses the existing `interrupt_id`, `tool`, `args`, and `description` shape returned by `/chat`. Approval arguments and descriptions use the same PII masking applied by `/chat`. Reading the queue does not resume an interrupt or change refund state. Entries are removed only when the corresponding `/approve` decision is processed; a subsequent pending interrupt replaces the prior entry for that thread.

### CORS

Browser requests use Starlette CORS middleware with an explicit origin allowlist from `FRONTEND_ALLOWED_ORIGINS` (comma-separated). The local default is `http://localhost:3000,http://127.0.0.1:3000`. Wildcard origins are forbidden. Only GET/POST and the content-type request header are allowed; credentials are disabled. Disallowed origins receive no CORS allow-origin response.

### Validation and errors

- Missing or wrongly typed required request fields are rejected by Pydantic/FastAPI with HTTP 422.
- A well-formed `/approve` request with no pending approval for that `thread_id` returns HTTP 409 and does not resume or alter another thread.
- Internal exceptions are not returned with stack traces, secrets, or raw personal data. Existing tool error handling and logging remain responsible for agent tool failures.

## 4. Business and safety rules

- **R24, R26, R27:** Reuse the exact five existing support tools and the existing checkpointer. `thread_id` identifies conversation memory; distinct IDs remain isolated.
- **R14, G8, G10:** Every refund remains gated by human approval and is revalidated by `Store.issue_refund` after approval. Rejection never executes the refund tool.
- **G1–G7, G9:** Existing input blocking, prompt-leak handling, PII masking, flagging, and call limits remain in the existing agent path. The API returns the agent’s post-middleware reply and does not bypass safety checks.
- **L1–L8:** Existing JSONL logging and summary behavior remain unchanged. API approval decisions use the existing `approval` event shape; API response serialization does not log unmasked personal data.
- Tickets and refunds remain in-memory per app/store instance; this API adds no persistence layer.

## 5. Acceptance criteria (Given / When / Then)

- **API-01:** Given an app factory with a supplied fake model and temporary log path, when a TestClient starts the app, then it builds the agent and store without calling a real model or sharing state with another app instance.
- **API-02:** Given a valid chat message, when `POST /chat` is called, then it returns the completed agent reply with the submitted `thread_id` and a response conforming to the Pydantic response model.
- **API-03:** Given two messages with the same `thread_id`, when the second request runs, then the model/agent can use the earlier conversation; a different `thread_id` has no access to that history.
- **API-04:** Given a model-requested `issue_refund`, when `POST /chat` runs, then the response has `status: "approval_required"` and masked approval details, and the store has no refund before staff approval.
- **API-05:** Given one pending refund and a rejection request, when `POST /approve` runs, then the same thread resumes, no refund is paid, and an `approval` event records `decision: "reject"` and the reason.
- **API-06:** Given one pending eligible refund and an approval request, when `POST /approve` runs, then the HITL-protected agent resumes, the store rechecks its refund rules, and the result/logs show only the store’s actual outcome and the staff approval.
- **API-07:** Given multiple pending refund actions, when staff call `/approve` once, then only the interrupt identified by the returned first pending approval is decided; another pending action requires another request and cannot be approved implicitly.
- **API-08:** Given tickets created through the existing agent/store, when `GET /tickets` is called, then it returns those records with summaries masked and does not mutate ticket state.
- **API-09:** Given refunds issued through the existing approved agent/store path, when `GET /refunds` is called, then it returns those records and does not issue or change a refund.
- **API-10:** Given existing JSONL events, when `GET /logs/summary` is called, then its response has exactly the eight existing summary keys and values from `summarize_logs()`.
- **API-11:** Given a malformed request or an approval for a thread with no pending refund, when the endpoint is called, then FastAPI returns the documented 422 or 409 response without changing another conversation or store state.
- **API-12:** Given a blocked input, leaking output, or personal data in an agent reply/approval/ticket summary, when handled or serialized through the API, then existing guardrails run and supported personal data is masked; no refund can bypass staff approval.
- **API-13:** Given pending refund interrupts in one app instance, when `GET /approvals` is called, then it returns the current masked pending details with thread IDs and does not resume or mutate them.
- **API-14:** Given configured allowed and disallowed origins, when browser preflights are made, then only explicitly allowed origins receive CORS permission; wildcard origins and credentials are not enabled.

## 6. Requirement-to-test mapping

| Requirement / criterion | Planned test | Implementation task |
|---|---|---|
| API-01 | `test_API01_app_factory_uses_injected_fake_and_isolates_state` | App factory and per-app resources |
| API-02 | `test_API02_post_chat_returns_typed_reply` | `POST /chat` normal completion |
| API-03 | `test_API03_chat_memory_is_scoped_by_thread_id` | Thread config and shared app checkpointer |
| API-04 | `test_API04_chat_returns_refund_approval_without_payment` | Pending HITL response |
| API-05 | `test_API05_reject_resumes_thread_without_refund_and_logs_reason` | `POST /approve` rejection and approval event |
| API-06 | `test_API06_approve_resumes_agent_and_store_rechecks_refund` | `POST /approve` approval flow |
| API-07 | `test_API07_each_pending_refund_requires_its_own_approval` | Per-call HITL resume selection |
| API-08 | `test_API08_get_tickets_returns_masked_store_records` | `GET /tickets` |
| API-09 | `test_API09_get_refunds_returns_store_records` | `GET /refunds` |
| API-10 | `test_API10_get_log_summary_returns_exact_counters` | `GET /logs/summary` |
| API-11 | `test_API11_invalid_requests_and_missing_approval_are_rejected_safely` | Pydantic validation and HTTP errors |
| API-12 | `test_API12_guardrails_and_privacy_are_preserved_over_http` | Existing middleware and safe response serialization |
| API-13 | `test_API13_get_approvals_lists_current_pending_interrupts_without_mutation` | Read-only approval projection |
| API-14 | `test_API14_cors_allows_only_configured_frontend_origins` | Explicit CORS configuration |

## 7. Not included

Authentication, login, JWT, RBAC, databases, persistence beyond current process memory, frontend work, RAG, Pinecone, Neon, real payments, endpoints beyond the approved staff queue projection, or new refund/ticket business rules.

## 8. Change log

- v1 (2026-12-22): Initial API scope and testable contracts for the five requested endpoints.
- v2 (2026-12-22): Specified explicit local frontend CORS and read-only `/approvals`; existing five route contracts and the HITL lifecycle remain intact.
