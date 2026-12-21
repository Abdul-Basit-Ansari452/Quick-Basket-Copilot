# Plan: Support agent and logs

- Spec: `specs/02-agent-logs/spec.md`
- Status: Ready for test-first implementation after approval

## 1. Approach

Build `copilot.agent.build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` with LangChain 1.x `create_agent` and the passed model. Load the supplied policies read-only and wrap the same `Store` instance with exactly five documented tools. Keep refund eligibility and mutations in Feature 1's `Store`; no tool reimplements those rules. If no checkpointer is supplied, create an `InMemorySaver` per agent and use `thread_id` for chat isolation.

Use `HumanInTheLoopMiddleware` to pause **before** `issue_refund`, with approve/reject decisions resumed on the same thread. Use middleware around tools for timing, masked call logs, and generic error recovery; keep raw exceptions away from the model and log. Agent lifecycle logging records one `message_in` and `message_out` per customer turn, including resumed turns without duplicate input events. The CLI owns the terminal approval interaction, logs its decision and reason, shows tool progress, and prints only the completed reply. `new` creates a new thread; `exit` ends the session.

Use the existing `copilot.config.get_model()` only at the CLI composition boundary and pass its model to `build_agent`. Tests pass `FakeChatModel` instead and use `tmp_path` for logs. Feature 3 will add input/output PII middleware, prompt-leak and input checks, flagging, and call limits in the documented locations. The reply display path must allow those checks to complete before printing; it does not token-stream model text. Approval is required already in this feature.

### Middleware order and run flow

1. Agent turn logging records incoming customer text after privacy masking; a resumed approval is not a new customer turn.
2. The model receives the policy-backed system prompt and the current thread's checkpointed history.
3. `HumanInTheLoopMiddleware` intercepts `issue_refund` before execution. The CLI displays the pending action and records an approve/reject reason; `Command(resume=...)` continues on the same thread. No automatic CLI approval.
4. Tool logging wraps execution, measures milliseconds, and records success/failure. Error recovery converts exceptions into a generic tool response so the agent can apologize and offer a ticket. Test the chosen middleware ordering so errors are visible to logging while raw exceptions are not exposed.
5. Completed replies are logged after masking and then displayed. Feature 3's after-model checks will run before this display boundary.

The implementation should use the current LangChain middleware APIs and verify interrupt/resume behavior with a fake model. The plan does not require real model calls.

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `copilot/agent.py` | New | Exact `TOOL_NAMES`, five typed, documented store tools, policy prompt, `create_agent`, memory, approval and tool/logging middleware. |
| `copilot/logs.py` | New | `log_event` and `summarize_logs` with the exact section 4 and 6 contract. |
| `copilot/cli.py` | New | `chat`, `logs`, and `logs --last 20`; terminal thread and approval handling. |
| `tests/test_agent.py` | New | Offline fake-model agent and CLI behavior tests. |
| `tests/test_logs.py` | New | JSONL, masking, summary, and log CLI tests. |
| `tests/fakes.py` | Changed only if needed | Extend the existing fake to express tool calls, approvals, and resume deterministically; never use a real model. |
| `copilot/store.py`, `copilot/safety.py`, `copilot/config.py` | Reused unchanged | Store decisions, `mask_pii`, and OpenAI settings. |
| `data/policies.md`, supplied datasets/templates/evals | Read only | Policy content and fictional examples remain intact. |

## 3. Data

- Runtime log path defaults to `logs/copilot.jsonl`, an ignored JSONL file. Tests supply `tmp_path / "copilot.jsonl"`.
- Required log shape: `{"time":"2026-12-21T14:05:09","level":"INFO","event":"tool_call","thread_id":"chat-1","tool":"get_order","args":{"order_id":"QB-1001"},"ok":true,"ms":3}`. `message_in` additionally has masked `text` of at most 500 characters and `chars`; `message_out` has masked `text`; `approval` has `tool`, `decision`, `reason`; `error` has `where`, `error`.
- `summarize_logs(path)` returns exactly `messages_in`, `messages_out`, `tool_calls`, `tool_errors`, `blocked`, `refunds_approved`, `refunds_rejected`, `errors`. Count `tool_errors` from failed `tool_call`; `blocked` from `guardrail_blocked` and `prompt_leak_blocked`; approved refunds from `issue_refund` decisions `approve` or `auto`; rejected refunds from `reject`; errors from level `ERROR`. A missing file yields eight zeros.
- The checkpointer holds per-thread conversation history; the `Store` instance holds tickets and refunds. Neither is module-global data.

## 4. Functions and boundaries

| Function or boundary | Input | Output | Rules |
|---|---|---|---|
| `log_event(path, event, level="INFO", **fields)` | Path, event, level, details | Appends one masked JSON line; returns the dict | L1-L6 |
| `summarize_logs(path)` | Log path | Exact eight-counter dict | L7 |
| `TOOL_NAMES` | Constant public list | Exact five ordered names | R24 |
| `build_agent(model, store, checkpointer=None, log_path="logs/copilot.jsonl")` | Passed model, store, optional checkpointer and log path | LangChain agent | R24-R29, L3-L6 |
| Five agent tools | Section 5 exact arguments | Text from the matching `Store` method | R24, R25, R28, L5 |
| CLI `chat` | Staff input and approval decisions | Tool progress, final reply, `new`/`exit` | R24, R26-R29, L3, L6 |
| CLI `logs` / `logs --last 20` | Selected log file | Summary / recent readable events | L7-L8 |

Apply `mask_pii` recursively to all string values in log fields, including dictionaries and lists, before truncating message text. Redact or omit API key fields and values. Do not log raw exception messages; use a generic customer-facing failure and sanitized `error` event. Do not write the log, key, or private data into tracked files.

## 5. Terminal behavior

- `uv run python -m copilot.cli chat` obtains `get_model()` and one `Store`, starts a thread, accepts customer messages, shows each tool action while working, and prints the complete reply after the run and installed checks.
- If `issue_refund` is proposed, show its tool and arguments, ask staff to approve or reject with a reason, log the decision, and resume the same thread. Rejection never invokes the store payment.
- `new` starts a fresh thread and `exit` ends. A broken tool produces a generic apology and ticket offer while preserving the chat.
- `uv run python -m copilot.cli logs` displays all eight summary values. `logs --last 20` displays at most 20 most recent records in readable form.

## 6. Test plan

Each test below uses a fake model or no model, fictional supplied data, and `tmp_path` for logs. Names include their criterion IDs. Write these failing tests before corresponding code. The 25 named tests exceed the required eight.

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_R24a_exact_five_tools_delegate_to_same_store` | R24-a | `tests/test_agent.py` |
| `test_R24b_refund_waits_for_approval_and_rejection_does_not_pay` | R24-b | `tests/test_agent.py` |
| `test_R24b_cli_rejection_does_not_execute_refund` | R24-b | `tests/test_agent.py` |
| `test_R24b_cli_approval_executes_eligible_refund` | R24-b | `tests/test_agent.py` |
| `test_R25a_prompt_contains_policies_and_tool_grounding` | R25-a | `tests/test_agent.py` |
| `test_R25b_prompt_covers_language_scope_and_ticket` | R25-b | `tests/test_agent.py` |
| `test_R26a_same_thread_remembers_prior_turn` | R26-a | `tests/test_agent.py` |
| `test_R26b_new_thread_has_no_prior_messages` | R26-b | `tests/test_agent.py` |
| `test_R27a_cli_shows_tools_before_final_reply` | R27-a | `tests/test_agent.py` |
| `test_R27b_cli_new_and_exit` | R27-b | `tests/test_agent.py` |
| `test_R28a_tool_exception_recovers_and_logs_safely` | R28-a | `tests/test_agent.py` |
| `test_R29a_agent_uses_passed_fake_and_cli_uses_config` | R29-a | `tests/test_agent.py` |
| `test_L1a_appends_jsonl_and_creates_parent` | L1-a | `tests/test_logs.py` |
| `test_L2a_chat_event_has_iso_time_level_event_thread` | L2-a | `tests/test_logs.py` |
| `test_L3a_feature_two_event_names_and_levels` | L3-a | `tests/test_logs.py` |
| `test_L3b_later_guardrail_events_use_warning_schema` | L3-b | `tests/test_logs.py` |
| `test_L4a_masks_nested_pii_before_message_truncation` | L4-a | `tests/test_logs.py` |
| `test_L4a_masks_personal_data_in_nested_field_names` | L4-a | `tests/test_logs.py` |
| `test_L4b_never_logs_api_key` | L4-b | `tests/test_logs.py` |
| `test_L5a_tool_logs_masked_args_status_and_duration` | L5-a | `tests/test_agent.py` |
| `test_L6a_approval_logs_decision_and_masked_reason` | L6-a | `tests/test_agent.py` |
| `test_L7a_summary_counts_exact_eight_fields` | L7-a | `tests/test_logs.py` |
| `test_L7b_missing_file_returns_eight_zeros` | L7-b | `tests/test_logs.py` |
| `test_L8a_cli_logs_displays_summary` | L8-a | `tests/test_logs.py` |
| `test_L8b_cli_last_twenty_readable_events` | L8-b | `tests/test_logs.py` |

Coverage includes one named test for each acceptance criterion. Fake scripted tool calls should cover all five actions; a fake interrupted `issue_refund` should cover both approval and rejection. No test calls `get_model()` unpatched, a real AI model, or an external API.

## 7. Risks and checks

- **Middleware order or interrupt semantics:** A tool might run before staff decision or a resumed run might double-log an incoming message. Verify both with fake calls and the actual checkpointed agent.
- **Tool error visibility:** Middleware may convert an exception before timing sees it. Assert `ok=false`, generic customer response, and a safe `error` event on the chosen order.
- **Privacy:** Nested fields, exception text, and long text can leak. Test all with fictional PII and a dummy key. Never include a live secret in tests.
- **Scope of safety checks:** Feature 3 owns G1-G7 and G9. This feature must keep the final display boundary after installed checks and enforce G8 now. Do not claim Feature 3 checks are implemented early.
- **Provider behavior:** The existing OpenAI configuration remains unchanged. Offline tests use `FakeChatModel`; a live API check is outside this test plan.

## 8. References

- [LangChain middleware](https://docs.langchain.com/oss/python/langchain/middleware/overview)
- [LangChain tools and tool error handling](https://docs.langchain.com/oss/python/langchain/tools)
- [Human-in-the-loop approval and resume](https://docs.langchain.com/oss/python/langchain/human-in-the-loop)
- [Short-term memory and thread IDs](https://docs.langchain.com/oss/python/langchain/short-term-memory)
- [Streaming updates](https://docs.langchain.com/oss/python/langchain/streaming)
