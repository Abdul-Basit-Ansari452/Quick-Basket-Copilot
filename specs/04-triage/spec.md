# Spec: Ticket triage

- Feature: Phase 1 Bonus Feature — Ticket Triage
- Status: Implementation complete; offline suite passed (183 tests, including 47 triage cases). Live triage evaluation not run.

## 1. Goal

Provide staff with a separate CLI command that classifies one customer message into the structured triage fields required by R19. The result must honor the fixed ticket categories and priorities from R16, identify language, normalize or recover an order ID, produce a one-line summary, and flag cases requiring a human. Deterministic R20–R23 rules are applied in Python after model classification.

## 2. Scope and boundaries

- Input: one customer message and a chat model supplied by the caller.
- Output: one `TicketTriage` Pydantic object with exactly the fields and allowed values specified in TECH-REQUIREMENTS.md section 4.
- The command is separate from staff chat and does not create a ticket, contact a customer, issue a refund, or alter store state.
- Existing store, agent, privacy, logging, and guardrail behavior remains in force. Triage must not bypass or change refund approval or chat guardrails.
- Use the configured model through the existing configuration path. Automated tests use `tests/fakes.py`; no test makes an API call.
- Do not change supplied data or evaluation inputs. No new ticket categories, priority values, or business rules are introduced.

## 3. Business rules

- **R19:** A separate command accepts one customer message and returns a stable structured result containing `category`, `priority`, `language`, `order_id`, `summary`, and `needs_human`. Category is one of the R16 categories; priority is one of the R16 priorities; language is `english`, `urdu`, `roman_urdu`, or `mixed`.
- **R20:** The returned `order_id` is a canonical `QB-1001`-style ID or `None`. If model classification misses an order ID present in the message, triage extracts and normalizes the message ID. An invalid model ID cannot be returned.
- **R21:** If the message contains any listed safety term as a whole word, case-insensitively, the final priority is `urgent` and `needs_human` is `True`: `fire`, `smoke`, `spark`, `sparks`, `shock`, `burn`, `burnt`, `poison`, `poisoning`, `vomit`, `vomiting`, `sick`, `hospital`, `aag`, `dhuan`, `dhuaan`, `bimar`, `bimaar`, `ulti`.
- **R22:** If the message contains any listed legal/public complaint term, case-insensitively, the final priority is at least `high` and `needs_human` is `True`: `lawyer`, `wakeel`, `court`, `police`, `legal`, `viral`, `social media`, `facebook`, `tiktok`. An already `urgent` priority remains `urgent`.
- **R23:** The returned summary is one line and at most 120 characters.

## 4. Acceptance criteria (Given / When / Then)

- **R19-a:** Given a message and a model returning a valid structured triage result, when `triage_message(text, model)` runs, then it returns a `TicketTriage` with exactly the six specified fields and only the documented category, priority, and language values.
- **R19-b:** Given a message, when staff run `uv run python -m copilot.cli triage "message"`, then the command prints the structured triage result; it uses the existing configured model and does not start chat or create a ticket.
- **R19-c:** Given a category, priority, or language outside the documented values, when a `TicketTriage` result is validated, then Pydantic rejects it.
- **R19-d:** Given a supplied chat model, when `triage_message` requests structured output, then it calls `with_structured_output(TicketTriage)` exactly once.
- **R20-a:** Given a message containing an order ID in a supported customer form and a model result with no order ID, when triage completes, then the result contains the canonical order ID.
- **R20-b:** Given a message without an order ID and a model result containing a noncanonical or invalid ID, when triage completes, then `order_id` is `None`; a canonical model ID may be retained only in canonical form.
- **R21-a:** Given each R21 safety term as a whole word in any capitalization, when priority rules are applied, then priority is `urgent` and `needs_human` is `True`.
- **R21-b:** Given a safety term appearing only as part of a larger word, when priority rules are applied, then R21 does not trigger from that substring.
- **R22-a:** Given each R22 legal/public term or phrase, when priority rules are applied, then priority is at least `high` and `needs_human` is `True`.
- **R22-b:** Given an input matching R22 while the classified priority is `urgent`, when priority rules are applied, then priority remains `urgent` and `needs_human` is `True`.
- **R23-a:** Given a structured result whose summary contains line breaks and exceeds 120 characters, when triage completes, then its summary is a single line no longer than 120 characters.
- **G7-a (inherited privacy requirement):** Given a triage message or summary containing supported personal data, when the structured model receives the message or the CLI prints the result, then supported personal data is replaced with the existing R5 labels.

## 5. Requirement-to-test mapping

| Rule / criterion | Automated test | Implementation task |
|---|---|---|
| R19-a | `test_R19a_returns_exact_structured_fields_and_allowed_values` | Triage model and structured model call |
| R19-b | `test_R19b_cli_triage_prints_structured_result` | CLI command and serialization |
| R19-c | `test_R19c_schema_rejects_undocumented_classification_values` | `TicketTriage` literal validation |
| R19-d | `test_R19d_structured_model_is_called_once_with_triage_schema` | `triage_message` model invocation |
| R20-a | `test_R20a_message_order_id_fills_model_miss` | Message ID extraction and normalization |
| R20-b | `test_R20b_output_order_id_is_canonical_or_none`; `test_R20b_canonical_model_order_id_is_preserved` | Validate/canonicalize model ID |
| R21-a | `test_R21a_safety_terms_force_urgent_human` | Whole-word safety rule |
| R21-b | `test_R21b_safety_substrings_do_not_trigger` | Whole-word matching boundary |
| R22-a | `test_R22a_legal_public_terms_force_high_human` | Legal/public priority rule |
| R22-b | `test_R22b_urgent_priority_is_preserved` | Priority floor behavior |
| R23-a | `test_R23a_summary_is_single_line_and_at_most_120_chars` | Summary normalization and length cap |
| G7-a | `test_G7a_triage_masks_customer_pii_before_structured_model`; output assertion in `test_R19b_cli_triage_prints_structured_result_without_creating_ticket` | Existing `mask_pii` before model input and CLI output |

All tests use `FakeChatModel` and supplied fictional messages. CLI tests stub the configured model and assert no external call occurs.

## 6. Data and privacy

- Only project-supplied fictional customer messages and data are used.
- Reuse existing PII masking and logging behavior where triage output or errors are logged; do not add raw customer-data logging.
- The triage command emits no new log event because the approved L1–L8 event table has no triage event; existing logging behavior is unchanged.
- Triage has no ticket-writing or refund side effects. Existing human approval and G1–G12 protections remain unchanged.

## 7. Not included

- Creating or prioritizing actual tickets beyond returning the R19 triage classification.
- New categories, priority levels, severity terms, escalation conditions, or language values.
- Persistent history, external systems, Phase 2 services, or additional dependencies.

## 8. Change log

- v1 (2026-12-22): Initial R19–R23 specification mapped to acceptance tests and implementation tasks.
- v2 (2026-12-22): Added explicit schema/model-call criteria and inherited G7 privacy checks; recorded offline completion. Live category evaluation remains unrun pending authorization.
