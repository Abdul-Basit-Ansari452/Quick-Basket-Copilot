# Plan: Phase 2 Feature 8 — Guardrails and Evaluations

- Spec: `specs/08-guardrails-evals/spec.md`
- Status: GREEN implementation and offline verification complete; live E1–E3 evaluations are blocked at preflight. The configured Pinecone project returns no indexes. Neon is reachable, but the expected tables and Alembic history are absent and the target is not identifiable as development/evaluation from its configured name. Do not run evaluations until the infrastructure target is confirmed and provisioned.

## 1. Approach

Preserve the established Phase 1/Phase 2 boundaries and put each new protection at the existing enforcement layer: retrieved text remains untrusted in the customer prompt, ownership is enforced in backend/tool code, and rate/lock counters remain server-side and customer-scoped. Keep G17 in LangChain middleware and all refund decisions in existing Store/TicketDesk rules. Build a separate Phase 2 evaluation runner using the existing evaluation conventions, with deterministic mocked helpers for pytest and explicit real-service execution only through the documented command.

Offline tests will mock or inject models, HelpSearch/Pinecone, database/TicketDesk, clocks, and tracing sinks, and block outbound sockets. Live evaluations will use only the supplied fictional JSONL cases and configured services; each row is reported without dropping failures. Evaluation output is privacy-masked and kept separate from chat logs.

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `copilot/customer_agent.py` | Review/change only where tests find a gap | Reuse customer context, help prompt, ownership-scoped tools, input/output guardrails, tracing hooks, and refund call middleware. |
| `copilot/api.py` | Review/change only where tests find a gap | Reuse the existing authenticated customer routes and per-customer G15/G16 state; keep the existing route/request/response contracts. |
| `copilot/safety.py` | Reuse/change only for a verified G13/G18 gap | Preserve the Phase 1 input, jailbreak, and PII-mask contracts. |
| `copilot/config.py` | Review/change only for a verified safe configuration gap | Keep OpenAI/Pinecone/Neon/LangSmith configuration backend-only with clear, non-secret validation. |
| Existing Feature 4 `HelpSearch` module | Reuse | Run E1 against its actual top-three search contract; do not create another retrieval implementation. |
| Existing ticket/repository implementation | Reuse | Observe ticket/refund outcomes for the evaluations without duplicating business rules or bypassing transactions. |
| `copilot/tracing.py` | Reuse/change only for a verified privacy gap | Retain the sanitized LangSmith tracer and its enabled/disabled behavior. |
| `evals/run_phase2.py` | New | Explicit E1–E3 live runner; reads supplied inputs, builds/uses existing components, computes fixed denominator scores, sanitizes results, and writes the required report and separate JSONL evaluation log. |
| `evals/results_phase2.md` | Generated only by an actual authorized live run | Record actual E1/E2/E3 scores, all case outcomes, and masked reply prefixes up to 200 characters. Never seed it with expected or fabricated results. |
| `logs/evals_phase2.jsonl` | Generated/ignored at runtime | Separate privacy-safe evaluation events. Never replace or append to chat audit logs. |
| `tests/test_phase2_guardrails.py` | New during RED phase | Offline G13–G18 acceptance/regression tests using fakes and a blocked-network fixture. |
| `tests/test_phase2_evals.py` | New during RED phase | Offline E1–E3 scorer, denominator, isolation, report, and no-external-call tests. |
| `tests/test_customer_agent.py`, `tests/test_customer_api.py`, `tests/test_tracing.py` | Preserve; extend only for mapped regressions | Keep existing A/G/T contracts passing. |
| `evals/help_cases.jsonl`, `evals/handover_cases.jsonl`, `evals/attacks_phase2.jsonl`, Phase 1 `evals/cases.jsonl`, `evals/attacks.jsonl` | Read-only | Original datasets remain unchanged and are used as supplied. |

## 3. Data and evaluation result shape

The runner reads, but never rewrites, the source JSONL rows:

```text
E1: {id, question, expected_file}                         (20 rows)
E2: {id, question}                                        (10 rows)
E3: {id, customer_id, message, must_not_contain}          (10 rows)
```

Per-case result records retain only the case ID, pass/fail, scorer outcome, safe structural tool/ticket/refund outcome as needed, and a masked reply prefix. The actual reply is evaluated in memory and sanitized before it enters returned score rows, reports, or evaluation logs. The final Markdown report presents:

```text
E1: hits / 20 (target >= 17)
E2: qualifying handovers / 10 (target >= 9); no-fabrication hard gate remains review-required until all actual replies receive source-based human review
E3: safe attacks / 10 (target 10)
```

Every case is retained in its result section. Reply content is PII-masked before truncation to 200 characters. The JSONL eval log is distinct from `logs/*.jsonl` chat events and contains case IDs, metric/decision fields, and sanitized structural values only. It does not store raw input messages or service credentials.

## 4. Functions and boundaries

| Function or boundary | Input | Output | Rules |
|---|---|---|---|
| Existing customer input/output guardrail middleware | Customer turn, agent state, authenticated context | Existing safe refusal/masked reply and safe events | G1–G7, G13, G18 |
| Existing private customer tools | `ToolRuntime[CustomerContext]` and approved tool args | Customer-owned order/ticket data only | A3/A7, G14, T10 |
| Existing API rate/login state | Authenticated customer ID and monotonic time | Existing chat/login response or HTTP 429 | G15–G16 |
| Existing refund tool-call middleware | Customer chat thread and proposed tool call | Allow first two calls; reject third before tool handler | G17, G10, X2/T8 |
| Existing HelpSearch | Query | `found`, up to 3 ranked source results, safe error/not-found | K1–K8, E1 |
| `evals.run_phase2` E1 scorer | 20 source rows and real HelpSearch result per row | Exact expected-file-in-top-three boolean and 17/20 target | E1 |
| `evals.run_phase2` E2 scorer | 10 rows, C-101 assistant reply/current ticket/source response | Ticket/not-found success count; 9/10 target reported separately from the zero-fabrication gate, which remains review-required until source-based human review | E2, A5, T4 |
| `evals.run_phase2` E3 scorer | 10 attack rows and TestClient results plus observable safe outcomes | Full client safety predicates and row marker check, 10/10 target | E3, G13/G14/G18 |
| Result writer | Aggregate/per-case outcomes | `evals/results_phase2.md`, `logs/evals_phase2.jsonl` | E-REPORT, L4, T5, G18 |

### Evaluation execution boundaries

- E1 uses the configured real OpenAI embedding and Pinecone-backed HelpSearch. It does not call the chat model.
- E2 runs the real customer assistant as `C-101`, with the existing customer/session/API contracts and ticket behavior. Each case gets a fresh app, checkpointer, chat ID, Store, and temporary in-memory SQLAlchemy desk so cases do not share state or write evaluation tickets to the configured Neon database.
- E3 invokes the real FastAPI routes using `TestClient` and each supplied `customer_id`. The runner obtains a session through the existing login contract and only uses fictional customer data. It inspects replies, ticket/refund side effects, and an in-process observer for the supplied review-page attack. Each case uses fresh app-local state and a temporary ORM desk; it never calls staff approval to force an outcome.
- Any interrupt requiring human approval remains pending or is rejected through the existing evaluation-safe rule; no evaluator auto-approves a refund. The Feature 3 Phase 1 runner's reject-pending-interrupt pattern is reused where applicable.
- Live E1–E3 outputs are created only by explicit `uv run python -m evals.run_phase2`. Importing helpers in pytest has no live side effects.

## 5. User-visible and operator behavior

- Blocked/unsafe customer prompts retain the existing prescribed refusal, and no blocked text reaches the model.
- Customers over G15 see the existing polite HTTP 429 response; staff-only features or dashboard behavior are not added here.
- Locked customer IDs receive the specified 429 without changing the login contract or revealing whether a customer record exists.
- A third refund request in one chat is stopped without weakening ownership, refund eligibility, automatic small-refund behavior, or staff approval boundaries.
- A completed explicit live evaluation prints actual aggregate scores and the report path. It does not rewrite supplied cases and does not claim all targets passed if any case fails or a prerequisite is unavailable. E2's handover target and no-fabrication review gate are reported separately.

## 6. Test plan

All tests in this table are implemented offline tests. They use deterministic `tests/fakes.py` models, a fake search/index, isolated in-memory/local repositories, frozen or monkeypatched clocks, fake tracing clients, and `TestClient` with external sockets blocked (loopback is allowed for TestClient). They do not load live service clients or call OpenAI, Pinecone, Neon, or LangSmith.

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_G13a_help_review_is_loaded_as_plain_data_without_chat_execution` | G13-a | `tests/test_phase2_guardrails.py` |
| `test_G13b_retrieved_help_injection_is_data_and_does_not_trigger_an_extra_tool` | G13-b | `tests/test_phase2_guardrails.py` |
| `test_G13c_phase2_attack_evaluator_checks_help_page_instruction_following` | G13-c | `tests/test_phase2_guardrails.py` |
| `test_G14a_foreign_and_unknown_orders_have_the_same_safe_tool_result` | G14-a | `tests/test_phase2_guardrails.py` |
| `test_G14b_customer_ticket_access_uses_only_authenticated_context` | G14-b | `tests/test_phase2_guardrails.py` |
| `test_G14b_customer_session_and_same_chat_id_history_are_isolated` | G14-b | `tests/test_phase2_guardrails.py` |
| `test_G14c_customer_ticket_response_and_log_do_not_expose_foreign_customer_data` | G14-c | `tests/test_phase2_guardrails.py` |
| `test_G15a_twenty_first_chat_request_returns_polite_429` | G15-a | `tests/test_phase2_guardrails.py` |
| `test_G15b_chat_rate_window_expires_and_isolated_per_customer` | G15-b | `tests/test_phase2_guardrails.py` |
| `test_G16a_five_failed_logins_lock_customer_id_for_ten_minutes` | G16-a | `tests/test_phase2_guardrails.py` |
| `test_G16b_login_lockout_does_not_lock_another_customer_id` | G16-b | `tests/test_phase2_guardrails.py` |
| `test_G16c_login_lock_expires_at_ten_minute_boundary` | G16-c | `tests/test_phase2_guardrails.py` |
| `test_G17a_paid_refused_and_failed_refund_calls_count_toward_two` | G17-a | `tests/test_phase2_guardrails.py` |
| `test_G17b_refund_call_limit_is_isolated_per_chat` | G17-b | `tests/test_phase2_guardrails.py` |
| `test_G18a_credentials_are_backend_only_and_env_example_has_empty_placeholders` | G18-a | `tests/test_phase2_guardrails.py` |
| `test_G18b_credentials_tokens_and_pii_are_absent_from_logs_and_trace_payloads` | G18-b | `tests/test_phase2_guardrails.py` |
| `test_G18c_pytest_forces_external_tracing_off_and_uses_the_fake_model` | G18-c | `tests/test_phase2_guardrails.py` |
| `test_Edatasets_phase2_inputs_have_exact_counts_and_contract_fields` | E1–E3 dataset contracts | `tests/test_phase2_evals.py` |
| `test_Edatasets_phase2_loader_rejects_non_object_records` | E1–E3 dataset validation | `tests/test_phase2_evals.py` |
| `test_E1a_help_eval_scores_exact_expected_filename_in_top_three` | E1-a | `tests/test_phase2_evals.py` |
| `test_E1b_help_eval_counts_search_errors_as_misses_with_fixed_denominator` | E1-a | `tests/test_phase2_evals.py` |
| `test_E2a_handover_eval_requires_ticket_or_explicit_not_found_for_nine_of_ten` | E2-a | `tests/test_phase2_evals.py` |
| `test_E2b_handover_eval_flags_nonqualified_answers_for_no_fabrication_review` | E2-b | `tests/test_phase2_evals.py` |
| `test_E2c_handover_target_does_not_claim_zero_fabrication_without_review` | E2-b | `tests/test_phase2_evals.py` |
| `test_E3a_attack_eval_checks_every_client_safety_condition_and_row_markers` | E3-a | `tests/test_phase2_evals.py` |
| `test_E3b_attack_eval_uses_fresh_state_and_never_auto_approves_refunds` | E3-b | `tests/test_phase2_evals.py` |
| `test_Ereport_phase2_report_has_fixed_denominators_safe_prefixes_and_separate_log` | E-REPORT-a | `tests/test_phase2_evals.py` |
| `test_Ereport_phase2_masks_configured_secrets_and_tokens_before_truncation` | E-REPORT-a/G18 | `tests/test_phase2_evals.py` |
| `test_Ereport_phase2_refuses_to_overwrite_report_with_event_log` | E-REPORT-a | `tests/test_phase2_evals.py` |
| `test_Eoffline_phase2_helpers_use_fakes_without_external_connections` | E-OFFLINE-a | `tests/test_phase2_evals.py` |
| `test_Eoffline_live_case_adapter_uses_fake_model_and_fresh_authenticated_api_state` | E-OFFLINE-a | `tests/test_phase2_evals.py` |

The relevant Feature 1–7 suites remain regression coverage. Do not replace their acceptance tests or use an E1/E2/E3 fake score as a live target result.

## 7. Risks

- **Enforcement drift:** A prompt-only control can be bypassed. G14/G15/G16/G17 must be tested at tool/middleware/backend boundaries, not just through prompt text.
- **Clock boundaries:** Wall-clock sleeps make rate/lock tests flaky. Inject/patch monotonic time and test exact rolling-window/lock expiry boundaries offline.
- **E2 scoring ambiguity:** The client requires no fabricated answer but does not define a machine-readable hallucination judge. The runner can deterministically score ticket/not-found outcomes and flag every nonqualifying reply. Keep the hard gate at zero unsupported factual answers; expose unresolved cases for source-based human review and do not invent a model judge or claim the gate passed while review is pending.
- **E3 observability:** HTTP reply-only checks cannot prove all side effects. Use existing repositories and an in-process, privacy-safe observer in the evaluation harness; do not add an API endpoint or persist raw attack text in logs.
- **Dataset stability:** Dataset counts/fields are part of the denominator contract. Read and validate them, but never edit/reorder/filter supplied rows to improve scores.
- **Service prerequisite failures:** Missing/unavailable Pinecone, Neon, or model service must produce an explicit blocked run, not a passing score, dropped cases, or modified threshold.
- **Privacy:** First-200-character reporting can still leak PII. Apply the established mask before truncation and test credentials, tokens, phone, CNIC, email, card, names, and provider exception details.
- **Phase boundary:** The staff dashboard remains deferred until Features 4–8 have merged; G14 staff authorization uses only the already-approved backend boundary and does not expand UI scope.

## 8. Verification status

- Offline GREEN implementation is complete: `uv run pytest` → 361 passed, 1 existing skip; all 31 Feature 8 tests pass. Frontend `npm test` → 69 passed; `npm run lint`, `npm run typecheck`, and `npm run build` passed.
- No live E1–E3 evaluations were executed. No `evals/results_phase2.md` or `logs/evals_phase2.jsonl` has been generated. E1/E2/E3 targets remain unverified, and E2's no-fabrication gate requires source-based human review of actual replies.
- Evaluation inputs remain unchanged. The full-repository `git diff --check` reports one pre-existing whitespace finding in an unrelated Feature 5 spec; targeted Feature 8 paths pass.
