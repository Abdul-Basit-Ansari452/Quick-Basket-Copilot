# Plan: Ticket triage

- Spec: `specs/04-triage/spec.md`
- Status: Implementation complete; `uv run pytest` passed (183 tests). No live evaluation was run.

## 1. Approach

Implement the narrow R19–R23 contract in `copilot/triage.py`, then expose it through the existing CLI. The caller supplies the model; `triage_message` calls `model.with_structured_output(TicketTriage)` once, then applies deterministic order-ID, priority, human-review, and summary rules in plain Python. Keep the model-produced baseline classification constrained to the documented schema. Do not add store or agent side effects.

## 2. Proposed architecture

1. `TicketTriage`: Pydantic model with exactly six fields: category, priority, language, order_id, summary, and needs_human. Constrain category, priority, and language to the literal values in R16/R19.
2. `triage_message(text, model)`: call the supplied model's structured-output runnable once, then pass its result and the original text to `apply_priority_rules`.
3. `apply_priority_rules(triage, text)`: plain Python. Reuse `normalize_order_id` to recover/canonicalize an order ID; apply R21 and R22 word/phrase checks; normalize summary to one line and cap it at 120 characters; return a new `TicketTriage`.
4. CLI: add `triage` with one message argument, obtain the model from `copilot.config.get_model()`, invoke `triage_message`, and print the structured result. Leave `chat` and `logs` behavior unchanged.
5. Tests: add `tests/test_triage.py`; script structured responses through the existing `FakeChatModel.structured_replies`. Stub the CLI model factory in command tests. No network or live model calls.

## 3. Sequential TDD implementation tasks

Each criterion is tested before its corresponding behavior. Run the focused test and then `uv run pytest` for every implementation task; mark a task complete only after its criterion and full suite pass.

1. **R19-c:** Use the existing failing invalid-value cases; implement `TicketTriage` with exactly the required fields and allowed values.
2. **R19-a, R19-d:** Use the existing structured-result and one-call tests; implement `triage_message` using one `with_structured_output(TicketTriage)` call and pass the result to deterministic post-processing.
3. **R20-a/b:** Add failing order-ID recovery and invalid-ID tests; implement canonical message extraction and safe output validation using `normalize_order_id`.
4. **R21-a/b:** Add failing whole-word safety-term tests, including substring boundaries; implement case-insensitive whole-word matching and urgent/human override.
5. **R22-a/b:** Add failing legal/public-term tests and urgent preservation; implement the R22 high-priority floor and human flag.
6. **R23-a:** Add failing summary normalization test; implement one-line whitespace normalization and 120-character cap.
7. **R19-b:** Add failing CLI test; wire the `triage` command to configured model and structured output while preserving existing commands.
8. **R19–R23:** Run full offline suite, verify no live-model use, review spec/test/task coverage, and record exact verification in this task file.

## 4. Requirement and test mapping

| Acceptance criterion | Test | Primary implementation |
|---|---|---|
| R19-a | `test_R19a_returns_exact_structured_fields_and_allowed_values` | `TicketTriage`, `triage_message` |
| R19-b | `test_R19b_cli_triage_prints_structured_result` | `copilot/cli.py` |
| R19-c | `test_R19c_schema_rejects_undocumented_classification_values` | `TicketTriage` |
| R19-d | `test_R19d_structured_model_is_called_once_with_triage_schema` | `triage_message` |
| R20-a | `test_R20a_message_order_id_fills_model_miss` | `apply_priority_rules` |
| R20-b | `test_R20b_output_order_id_is_canonical_or_none`; `test_R20b_canonical_model_order_id_is_preserved` | `apply_priority_rules` |
| R21-a | `test_R21a_safety_terms_force_urgent_human` | `apply_priority_rules` |
| R21-b | `test_R21b_safety_substrings_do_not_trigger` | `apply_priority_rules` |
| R22-a | `test_R22a_legal_public_terms_force_high_human` | `apply_priority_rules` |
| R22-b | `test_R22b_urgent_priority_is_preserved` | `apply_priority_rules` |
| R23-a | `test_R23a_summary_is_single_line_and_at_most_120_chars` | `apply_priority_rules` |
| G7-a | `test_G7a_triage_masks_customer_pii_before_structured_model`; output assertion in the R19-b CLI test | `triage_message`, CLI output |

## 5. Files

- New runtime module: `copilot/triage.py`.
- CLI change: `copilot/cli.py`.
- New offline tests: `tests/test_triage.py`.
- This feature's planning files: `specs/04-triage/spec.md`, `plan.md`, `tasks.md`.
- No changes to datasets, Feature 1–3 rules, or dependencies are planned.

## 6. Verification and risks

- At least six tests are required; the nine mapped criteria above each receive a named test. Parameterize exhaustive R21/R22 term coverage within their named tests.
- Verify Pydantic structured output is supported by the existing fake's `with_structured_output` method and that CLI tests replace `get_model` before invocation.
- Use whole-word boundaries so terms inside longer words do not trigger R21/R22; preserve the exact documented term sets.
- Summary truncation must stay at 120 characters after converting line breaks to spaces.
- Preserve all Feature 1–3 tests and avoid running a real model in pytest.
