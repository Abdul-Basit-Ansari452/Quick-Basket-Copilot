# Tasks: Backend API

- Spec: `specs/05-backend/spec.md`
- Plan: `specs/05-backend/plan.md`
- Status: Complete; all 11 tasks verified, including frontend integration

Execute tasks sequentially. For each behavior, write/run the named failing `TestClient` test before implementing it, then run the focused test and `uv run pytest`. Tests use `FakeChatModel`, temporary log files, and no network. Preserve the existing console agent, all Feature 1–4 tests, approval gates, and supplied data.

## Sequential tasks

- [x] **1 (dependencies):** Add FastAPI and Uvicorn as runtime dependencies and HTTPX as a test dependency using uv; run `uv sync` and the existing full suite. | `pyproject.toml`, `uv.lock`
- [x] **2 (API-01–API-12 RED phase):** Create `tests/test_api.py` with all named endpoint, state, approval, validation, privacy, guardrail, and summary tests mapped below. Verify failures are implementation-related while the existing 183 tests remain passing. | `tests/test_api.py`
- [x] **3 (API-01, API-11):** Implement `create_app`, app-scoped Store/agent/checkpointer state, lazy configured model resolution, and Pydantic request/response models; verify fake injection, app-instance isolation, and request validation / safe 409 handling. Focused: `uv run pytest tests/test_api.py -k "API01 or API11"` (2 passed). | `copilot/api.py`, `tests/test_api.py`
- [x] **4 (API-02, API-03):** Implement normal `POST /chat` handling with the supplied `thread_id`; verify completed reply shape, same-thread memory, and different-thread isolation. Focused: `uv run pytest tests/test_api.py -k "API02 or API03"` (2 passed). | `copilot/api.py`, `tests/test_api.py`
- [x] **5 (API-04, API-07):** Implement API per-call HITL approval flow and one pending-approval projection; verify the interrupt ID/details are returned and no refund executes before a decision. Focused: `uv run pytest tests/test_api.py -k "API01 or API02 or API03 or API04"` (4 passed); existing agent/guardrail regression (37 passed). API-07 continuation is verified with task 6. | `copilot/api.py`, `copilot/agent.py`, `tests/test_api.py`
- [x] **6 (API-05, API-06, API-07):** Implement `POST /approve`; resume exactly one interrupt keyed by its LangGraph interrupt ID, pass rejection reason to HITL, log the staff decision in the existing format, return any next pending approval, and preserve Store refund revalidation. Focused: `uv run pytest tests/test_api.py -k "API04 or API05 or API06 or API07 or API11"` (5 passed). | `copilot/api.py`, `tests/test_api.py`
- [x] **7 (API-08, API-09):** Implement `GET /tickets` and `GET /refunds` over the current app Store; mask ticket summaries and verify read-only behavior. Focused: `uv run pytest tests/test_api.py -k "API08 or API09"` (2 passed). | `copilot/api.py`, `tests/test_api.py`
- [x] **8 (API-10):** Implement `GET /logs/summary` by calling `summarize_logs` and validate its exact eight-field response. Focused: `uv run pytest tests/test_api.py -k "API10"` (1 passed). | `copilot/api.py`, `tests/test_api.py`
- [x] **9 (API-11, API-12):** Verify malformed requests, unknown/no-pending approval, guardrail refusal, PII masking, generic error responses, and absence of secret/raw personal data over HTTP. Focused API suite: `uv run pytest tests/test_api.py` (12 passed). | `copilot/api.py`, `tests/test_api.py`
- [x] **10 (regression/manual verification):** Run full `uv run pytest`; verify all previous 183 tests and new API tests pass, no test reaches a network/model, no dataset changes, review all files and git status, and record manual commands/results. Result: 195 passed; API tests use the fake model and allow only TestClient loopback sockets. | All backend files



## Pending integration work

- [x] **11 (API-13/API-14 integration):** Implement read-only `/approvals` over existing in-memory pending interrupt state, preserve masked details and remove only after `/approve`; configure explicit `FRONTEND_ALLOWED_ORIGINS`, GET/POST, Content-Type, and disabled credentials; reject wildcard configuration. Focused API suite: 15 passed. Complete offline suite: 198 passed (195 previous + 3 integration tests). | `tests/test_api.py`, `copilot/api.py`, `.env.example`

## Coverage checklist

| Criterion | Named test | Task |
|---|---|---|
| API-01 | `test_API01_app_factory_uses_injected_fake_and_isolates_state` | 2, 3 |
| API-02 | `test_API02_post_chat_returns_typed_reply` | 2, 4 |
| API-03 | `test_API03_chat_memory_is_scoped_by_thread_id` | 2, 4 |
| API-04 | `test_API04_chat_returns_refund_approval_without_payment` | 2, 5 |
| API-05 | `test_API05_reject_resumes_thread_without_refund_and_logs_reason` | 2, 6 |
| API-06 | `test_API06_approve_resumes_agent_and_store_rechecks_refund` | 2, 6 |
| API-07 | `test_API07_each_pending_refund_requires_its_own_approval` | 2, 5, 6 |
| API-08 | `test_API08_get_tickets_returns_masked_store_records` | 2, 7 |
| API-09 | `test_API09_get_refunds_returns_store_records` | 2, 7 |
| API-10 | `test_API10_get_log_summary_returns_exact_counters` | 2, 8 |
| API-11 | `test_API11_invalid_requests_and_missing_approval_are_rejected_safely` | 2, 3, 9 |
| API-12 | `test_API12_guardrails_and_privacy_are_preserved_over_http` | 2, 5, 9 |
| API-13 | `test_API13_get_approvals_lists_current_pending_interrupts_without_mutation` | 11 |
| API-14 | `test_API14_cors_allows_only_configured_frontend_origins`, `test_API14_cors_rejects_wildcard_configuration` | 11 |

## Manual verification commands (after implementation)

Start the local server:

```powershell
uv run uvicorn copilot.api:app --host 127.0.0.1 --port 8000
```

Swagger UI: `http://127.0.0.1:8000/docs`

Start/resume a chat (same `thread_id` preserves memory):

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/chat -ContentType 'application/json' -Body '{"thread_id":"staff-1","message":"Where is order QB-1005?"}'
```

If `/chat` returns `status: approval_required`, use its thread and ask staff to approve or reject with a reason:

```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/approve -ContentType 'application/json' -Body '{"thread_id":"staff-1","decision":"reject","reason":"Staff declined the refund"}'
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/approve -ContentType 'application/json' -Body '{"thread_id":"staff-1","decision":"approve","reason":"Staff approved after reviewing eligibility"}'
```

Read current state and logging summary:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/tickets
Invoke-RestMethod http://127.0.0.1:8000/refunds
Invoke-RestMethod http://127.0.0.1:8000/logs/summary
Invoke-RestMethod http://127.0.0.1:8000/approvals
```

Expected: chat returns a completed reply or one masked pending approval; rejection never adds a refund; approval executes only after the Store’s rules pass; collection routes return existing in-memory records; summary contains the exact eight counters. The server requires configured OpenAI settings for real requests. The TestClient suite remains offline and uses the fake model.
