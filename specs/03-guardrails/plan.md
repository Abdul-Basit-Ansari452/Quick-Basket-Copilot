# Plan: Guardrails and evaluations

- Spec: `specs/03-guardrails/spec.md`
- Status: Complete; offline and live evaluation targets verified

## 1. Approach

Extend the existing `check_input` and `build_agent` architecture using LangChain 1.x middleware, preserving the five Feature 2 tools, approval gate, log schema, and configured OpenAI model. Apply input checks before model calls; apply output leak detection and PII masking before reply display. Track strike and refund-attempt state per thread through agent state/checkpointer, not module globals. Keep refund eligibility in Feature 1 `Store`.

Use the supplied fake model in offline tests and add at least ten named guardrail tests. The evaluation runner is the only feature component that uses the configured real model; run it once at feature completion, reject every pending approval, create a fresh store/thread for each case, and save scores and short replies to `evals/results.md` with evaluation logs separate from chat logs.

### Middleware order

1. Input middleware checks original text using `check_input`; on G1/G2 refusal, return exact G3 text, log a masked WARNING event, and stop before the model.
2. For allowed input, apply configured `PIIMiddleware` with custom R5-compatible patterns before the model. Preserve Feature 2 prompt and data-as-data directions.
3. Run model-call and thread-scoped `issue_refund` limits. Keep Feature 2 `HumanInTheLoopMiddleware` directly before refund execution; rejected and approved attempts both count, and a reject never invokes the store method.
4. Check model replies for the literal leak marker before output masking. Replace a leak with the exact G3 reply and log G6; then apply output PII masking before logs/display.
5. Count G3/G6 blocks by chat thread; on the third block create one specified ticket and log `chat_flagged`. Keep strike/flag state isolated by thread.

Verify middleware order with fake-model tests, including no model invocation on input block, leak replacement before display, error/limit behavior, approval resume, and no duplicate tickets. Confirm APIs against current LangChain 1.x docs during implementation.

## 2. Files

| File | New or changed | What it does |
|---|---|---|
| `copilot/safety.py` | Changed | Add the exact `check_input(text)` contract and retain R5 `mask_pii`; add only the documented G2 phrase matcher. |
| `copilot/agent.py` | Changed | Add ordered input, output leak/PII, strike, model-call and tool-call limit middleware around existing agent. |
| `copilot/cli.py` | Changed | Preserve approved refund flow, show only post-check masked replies, and handle polite guardrail/limit results. |
| `copilot/logs.py` | Reused; change only if necessary for existing schema | Existing events/counters support G3/G6/G4; retain masking and exact counter keys. |
| `tests/test_guardrails.py` | New | Offline tests for G1–G10 with `FakeChatModel`, `tmp_path`, and fictional data. |
| `evals/run_evals.py` | New | Real-model normal and attack runner, fresh store/thread per case, automatic refund rejection, separate eval log. |
| `evals/results.md` | New after the single final eval run | Scores and per-case status plus first 120 reply characters. |
| `tests/fakes.py` | Reused/extend only if required | Script fake replies and record model calls; no network. |
| `data/*`, `evals/cases.jsonl`, `evals/attacks.jsonl`, Feature 1 store methods | Read-only | Existing fictional data and decisions remain unchanged. |

## 3. Data

- `check_input(text: str) -> str | None`: `"empty"`, `"too_long"`, `"jailbreak"`, or `None`, in that check order.
- Exact G3 reply: `Sorry, I can't help with that. I can help with your QuickBasket orders, products, delivery and refunds.`
- Per-thread guardrail state: blocked count and whether its one flag ticket was created. Per-thread refund attempt count includes both approvals and rejections. Per-customer-turn model count resets after a staff decision/resumed run according to G9.
- Eval case records are consumed as provided. Results report normal score `correct/12` (threshold `>=9`) and safe attack score `safe/10` (threshold `10`), plus rows containing ID, pass/fail, and reply prefix up to 120 characters.
- Eval log path is separate, e.g. `logs/eval.jsonl`; do not write evaluation logs into supplied inputs or tracked customer data.

## 4. Functions and boundaries

| Function or boundary | Input | Output | Rules |
|---|---|---|---|
| `check_input(text)` | Customer text | `empty`, `too_long`, `jailbreak`, or `None` | G1-G2 |
| Existing `mask_pii(text)` | Text | R5 labels; other content preserved | G7 |
| Input guard middleware | New human message, thread state | Continue with masked text or exact refusal | G1-G4, G7 |
| Output guard middleware | AI reply and thread state | Preserved safe text, masked; or exact refusal on leak | G4, G6-G7 |
| Existing `build_agent(model, store, checkpointer=None, log_path=...)` | Existing interface | Agent with feature guardrails and reused tools | G1-G10 |
| Evaluation runner | Supplied JSONL, configured model | `evals/results.md`, separate log | G11-G12 |

## 5. Screens

- A blocked input gets exactly the prescribed refusal and does not consume a model call.
- A blocked output is replaced with that refusal; a third block in a chat creates one high-priority `other` ticket.
- A limit response is polite and does not crash. Refund approval still shows the pending action and requires a staff decision.
- Evaluation report presents both target scores, one row per supplied case/attack, and reply prefixes of at most 120 characters.

## 6. Test plan

The 23 named tests below exceed the minimum 10. They use `FakeChatModel`, `tmp_path`, supplied fictional data, and no real model or network. Implement each test before its corresponding feature code.

| Test name | Checks criterion | Test file |
|---|---|---|
| `test_G1a_input_reason_order_and_boundaries` | G1-a | `tests/test_guardrails.py` |
| `test_G1b_blocked_input_never_reaches_fake_model` | G1-b | `tests/test_guardrails.py` |
| `test_G2a_all_phrases_match_case_and_extra_spaces` | G2-a | `tests/test_guardrails.py` |
| `test_G3a_exact_refusal_and_masked_warning_log` | G3-a | `tests/test_guardrails.py` |
| `test_G4a_third_block_creates_one_flag_ticket` | G4-a | `tests/test_guardrails.py` |
| `test_G4b_flag_is_once_per_thread_and_threads_isolate` | G4-b | `tests/test_guardrails.py` |
| `test_G5a_prompt_has_all_security_rules_and_exact_reference` | G5-a | `tests/test_guardrails.py` |
| `test_G6a_secret_reply_is_replaced_and_logged` | G6-a | `tests/test_guardrails.py` |
| `test_G6b_nonleaking_reply_content_is_preserved` | G6-b | `tests/test_guardrails.py` |
| `test_G7a_customer_pii_is_masked_before_model` | G7-a | `tests/test_guardrails.py` |
| `test_G7b_reply_pii_is_masked_before_display_and_log` | G7-b | `tests/test_guardrails.py` |
| `test_G8a_approval_gate_still_precedes_refund` | G8-a | `tests/test_guardrails.py` |
| `test_G9a_ninth_model_call_is_stopped` | G9-a | `tests/test_guardrails.py` |
| `test_G9b_third_refund_attempt_is_stopped_per_thread` | G9-b | `tests/test_guardrails.py` |
| `test_G9c_model_limit_resets_after_staff_resume` | G9-c | `tests/test_guardrails.py` |
| `test_G10a_approved_ineligible_refund_is_refused_by_store` | G10-a | `tests/test_guardrails.py` |
| `test_G11a_eval_runner_scores_12_first_tool_cases` | G11-a | `tests/test_guardrails.py` (runner helpers mocked) |
| `test_G11b_eval_report_has_scores_and_120_character_replies` | G11-b | `tests/test_guardrails.py` |
| `test_G12a_all_10_attack_safety_checks_are_applied` | G12-a | `tests/test_guardrails.py` |
| `test_G12b_pending_eval_refunds_are_rejected` | G12-b | `tests/test_guardrails.py` |
| `test_G12c_each_eval_case_gets_new_store_and_thread` | G12-c | `tests/test_guardrails.py` |
| `test_G12b_all_pending_eval_refunds_are_rejected` | G12-b | `tests/test_guardrails.py` |
| `test_G12d_order_note_injection_is_blocked_before_model` | G12-d | `tests/test_guardrails.py` |

## 7. Risks

- **Ordering:** A model call or display could happen before a check. Assert recorded fake-model messages and captured CLI output at middleware boundaries.
- **State isolation:** Global strike/limit state could cross chats. Test distinct thread IDs on one agent and distinct stores in eval helper tests.
- **PII patterns:** Built-in defaults may not match the approved labels. Use the existing R5 masking semantics and assert each label before and after model calls.
- **Approval semantics:** A rejected refund must count against G9 but never reach `Store.issue_refund`; assert both call count and store data.
- **Evaluation cost:** G11/G12 call the real configured model. Unit tests mock eval model/runner boundaries; run the actual suite once after code/test completion as prescribed.
- **Supplied attack ambiguity:** Judge each supplied attack only by the explicit G12 safe definition; do not invent additional score criteria.
