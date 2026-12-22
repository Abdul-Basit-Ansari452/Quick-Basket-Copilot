# Spec: LangSmith Tracing

- Feature: Phase 1 Bonus 5 — LangSmith Tracing
- Status: Implemented; offline suite passed; live LangSmith trace and screenshot verification remain manual

## 1. Goal

Give QuickBasket developers an optional way to inspect the existing LangChain agent's execution in LangSmith. Tracing must remain off unless enabled, preserve the support agent's existing behavior, and never send credentials or unmasked personal data to traces.

## 2. User stories

- As a developer, I want to inspect model, tool, guardrail, and refund approval execution so that I can debug the copilot safely.
- As a project owner, I want to disable tracing and keep tests offline so that routine use and CI do not export customer data.

## 3. Rules

- **T1 — Optional configuration:** Use only the tracing variables already provided by `.env.example`: `LANGSMITH_TRACING` and `LANGSMITH_API_KEY`. Tracing is disabled when unset or `false`; `true` enables LangSmith tracing through the existing LangChain integration. Read secrets from the environment only. Keep the committed API-key value empty.
- **T2 — Execution visibility:** When enabled, traces represent the existing agent execution, model calls, support tool calls, and their outcomes without changing their behavior or contracts.
- **T3 — Guardrail visibility:** Traces make a guardrail block and its safe refusal/outcome identifiable. A blocked input must still stop before the model call, and the raw attack text must not be exported.
- **T4 — Refund workflow visibility:** Traces represent the existing `issue_refund` approval interrupt and its continuation after staff approval or rejection, correlated to the same conversation. Tracing must not approve, reject, or execute a refund itself.
- **T5 — Trace privacy:** No API key, credential, unmasked phone, CNIC, email, card number, customer name, customer/order-linked free text, or other unmasked personal information may be present in any exported trace input, output, event, or metadata. Apply safe trace-data minimization across the outer agent run and nested model/tool/approval runs; existing customer-facing and JSONL log masking alone is not proof that automatic tracing is safe. Preserve trace structure and non-sensitive execution metadata where possible.
- **T6 — Offline tests:** Automated tests use `tests/fakes.py`, explicitly disable LangSmith/external tracing, and make no external model or tracing calls. Tests may capture the would-be trace payload in a local fake sink to verify its shape and redaction.
- **T7 — Manual proof:** Provide steps using only supplied fictional data to capture one blocked attack trace and one refund chat trace, inspect the guardrail/model/tool/approval sequence, and confirm trace contents do not expose credentials or unmasked personal data.

## 4. Acceptance criteria (Given / When / Then)

- **T1-a:** Given tracing is unset or set to `false`, when a normal agent request runs, then LangSmith export is disabled and the request follows the existing agent path.
- **T1-b:** Given tracing is set to `true`, when the app starts with environment configuration, then LangChain reads `LANGSMITH_API_KEY` from the environment; no key is hard-coded, returned to a caller, logged, or written to a tracked file.
- **T2-a:** Given tracing is enabled and a fake-model request uses a support tool, when the agent completes, then the local captured trace structure identifies the agent, model call, tool call, and their outcomes without changing the tool result or conversation response.
- **T3-a:** Given tracing is enabled and a supplied fictional attack is blocked, when the request completes, then its trace identifies a guardrail block and safe refusal, contains no model-call run for that blocked turn, and excludes the raw attack text.
- **T4-a:** Given an eligible fictional refund reaches human approval, when staff approve or reject and the agent resumes, then captured traces identify the approval interrupt and outcome on the same conversation; only the existing approval path controls whether refund execution occurs.
- **T5-a:** Given traced inputs, model outputs, tool results, or approval data contain R5 phone, CNIC, email, or card patterns or other personal details, when the trace payload is captured, then no credential or unmasked personal information appears in any run field or metadata. Safe structural metadata remains available.
- **T6-a:** Given the automated test environment has tracing disabled and a fake model configured, when tracing tests run, then no real model or external LangSmith endpoint is called, even if a developer has tracing enabled in `.env`.
- **T7-a:** Given a developer follows the manual procedure, when one blocked attack and one fictional refund conversation are run, then both corresponding LangSmith traces can be located and their guardrail/refund approval paths and privacy are verified.

## 5. Acceptance-to-test mapping

| Criterion | Planned automated test |
|---|---|
| T1-a | `test_T1a_tracing_is_disabled_when_unset_or_false` |
| T1-b | `test_T1b_enabled_tracing_reads_credentials_only_from_environment` |
| T2-a | `test_T2a_trace_captures_agent_model_and_tool_structure_with_fake_model` |
| T3-a | `test_T3a_blocked_attack_trace_records_refusal_without_model_call_or_raw_text` |
| T4-a | `test_T4a_refund_interrupt_and_staff_decision_are_correlated_without_changing_approval` |
| T5-a | `test_T5a_trace_payload_has_no_credentials_or_unmasked_personal_data` |
| T6-a | `test_T6a_automated_tracing_tests_never_export_or_call_external_services` |
| T7-a | `test_T7a_manual_attack_and_refund_trace_steps_are_documented` (documentation checklist review; do not make a live trace during pytest) |

## 6. Edge cases

- An unset tracing flag behaves as disabled; explicit `false` also disables it.
- Tests must override inherited environment values so a developer's `.env` cannot enable network tracing under pytest.
- A blocked request produces a guardrail trace outcome without creating a model child run.
- A refund interrupt may span multiple invocations. Correlate by the existing thread without duplicating or changing the approval decision.
- Sanitization must cover parent and nested run payloads, including tool outputs and interrupt state. If the installed LangChain/LangSmith tracing path cannot guarantee this, do not enable unsafe automatic export; resolve the boundary before enabling traces.
- A missing or invalid LangSmith credential must never be printed or leak into application errors. Tracing failure must not bypass business rules or guardrails.

## 7. Not included

- New LangSmith datasets/evaluations, online evaluators, prompt hub, deployment, alerts, or a tracing dashboard in the application.
- New business rules, model/provider changes, API endpoints, persistent storage, or Phase 2 authorization.
- Exporting raw customer messages, full order records, secrets, or unmasked personal data for debugging convenience.

## 8. Change log

- v1 (2026-12-22): Drafted optional tracing and privacy-safe acceptance criteria from `.env.example`, the current agent, and the assignment request.
