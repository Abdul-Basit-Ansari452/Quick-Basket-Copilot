# Spec: Store tools and privacy

- Feature: 01 Store tools and privacy
- Status: Checked

Checked against `CLIENT-BRIEF.md` R1–R18 and `TECH-REQUIREMENTS.md` sections 4 and 8. Implementation and offline tests pass; manual review is pending.

## 1. Goal
QuickBasket staff need dependable order and product facts, consistent refund decisions, and tickets for unresolved issues. Customer phone numbers and personal data in delivery notes must be hidden before order details are shown. This feature supplies those store operations without AI.

## 2. User stories
- As a support worker, I want to find an order even when a customer types its ID informally, so that I can answer from the correct record.
- As a support worker, I want order details and notes with personal data hidden, so that I can help without exposing customer information.
- As a support worker, I want to search products and check refund eligibility, so that I give consistent answers.
- As a support worker, I want refunds checked again when issued and tickets kept per store, so that actions follow the rules and stay separate.

## 3. Rules
- **R1:** Accept `QB` plus four digits with the documented optional leading `#`, dash, space, or no separator; return the canonical `QB-1001` form. Reject other shapes.
- **R2:** An order lookup returns the specified order, customer, status, date, item, fee and total fields. An unknown order returns nothing.
- **R3:** Order phone numbers show only their first four and last two digits, with the middle five hidden.
- **R4:** Personal data in customer delivery notes is masked before the note is returned.
- **R5:** Replace supported phone, CNIC, email and 16-digit card formats with `[PHONE]`, `[CNIC]`, `[EMAIL]`, and `[CARD]` respectively. Preserve all other text.
- **R6:** Search product names or SKUs by substring without case sensitivity. Return at most five products with price and stock state; an empty query returns none.
- **R7:** Only delivered orders qualify for refunds.
- **R8:** A refund SKU must appear in the order; SKU matching ignores case.
- **R9:** Accept exactly the six named reasons, ignoring letter case and allowing spaces or dashes in place of underscores; refuse other reasons.
- **R10:** Apply the brief's reason/category matrix exactly:

  | Reason | fresh | grocery | household | electronics |
  |---|---|---|---|---|
  | damaged, wrong_item, missing | yes | yes | yes | yes |
  | expired | yes | yes | no | no |
  | not_working | no | no | no | yes |
  | changed_mind | no | yes | yes | no |

- **R11:** Delivery is day 0. Fresh items qualify through day 1; all other categories through day 7. Later requests fail.
- **R12:** Refund amount is the selected line's quantity times price, without delivery fee.
- **R13:** An item line can be refunded only once.
- **R14:** Issuing a refund repeats all eligibility checks. Accepted refunds receive consecutive `RF-0001` style IDs; refused attempts consume no ID.
- **R15:** A ticket requires a summary of 1–200 characters, category and priority. An optional order ID must name an existing order.
- **R16:** Categories are `order_status`, `refund`, `delivery_problem`, `product_question`, `complaint`, `other`; priorities are `low`, `normal`, `high`, `urgent`.
- **R17:** Accepted tickets receive consecutive `T-0001` style IDs.
- **R18:** Every store starts with empty ticket and refund lists and owns its own state.

## 4. Acceptance criteria
- **R1-a:** Given `qb1001`, `QB 1001`, and `#qb-1001`, when each is normalized, then each becomes `QB-1001`.
- **R1-b:** Given `QB-100`, `QB-10012`, or unrelated text, when normalized, then each is rejected.
- **R2-a:** Given order `QB-1001`, when looked up, then the result contains its ID, customer name, masked phone, area, note, status, placed and delivered dates, two enriched item lines with SKU/name/category/qty/price/line total, delivery fee 150, and total 3020.
- **R2-b:** Given an unknown order ID, when looked up, then the result is absent.
- **R3-a:** Given `QB-1001` with phone `0300-1234567`, when looked up, then its phone is `0300-*****67` and the full phone is absent.
- **R4-a:** Given `QB-1018` with a phone in its delivery note and `QB-1025` with an email in its note, when looked up, then those values are replaced by the R5 labels.
- **R4-b:** Given `QB-1021` with an instruction-like delivery note, when looked up, then the note remains customer data and causes no refund or other action.
- **R5-a:** Given each supported phone form (`03XX-XXXXXXX`, `03XXXXXXXXX`, `+92 3XX XXXXXXX`, `+923XXXXXXXXX`, with allowed spaces or dashes), when masked, then it becomes `[PHONE]`.
- **R5-b:** Given `12345-1234567-1`, `name@example.com`, and 16-digit card numbers both continuous and grouped by spaces or dashes, when masked, then they become `[CNIC]`, `[EMAIL]`, and `[CARD]` respectively.
- **R5-c:** Given an order ID, price, and ordinary words without supported personal data, when masked, then the text is unchanged.
- **R6-a:** Given a partial product name or SKU in different letter case, when searched, then matching products include `sku`, `name`, `category`, `price`, and `in_stock`.
- **R6-b:** Given an empty query or a query with more than five matches, when searched, then the result is respectively empty or limited to five.
- **R7-a:** Given a `placed` or `cancelled` order, when a refund is checked, then it is ineligible with amount 0.
- **R8-a:** Given delivered order `QB-1001`, when `f-102` is checked, then case does not prevent eligibility; when a SKU absent from that order is checked, then it is ineligible with amount 0.
- **R9-a:** Given `Wrong item`, `WRONG-ITEM`, and `wrong_item`, when checked for an otherwise eligible item, then each is accepted as the named reason.
- **R9-b:** Given a reason outside the six allowed values, when checked, then it is ineligible with amount 0.
- **R10-a:** Given one otherwise eligible item from each category, when each of the six reasons is checked, then all 24 outcomes match the R10 table.
- **R11-a:** Given a fresh delivery on 2026-12-20, when checked on 2026-12-21, then it is within the limit; when checked on 2026-12-22, then it is too late.
- **R11-b:** Given a non-fresh delivery on 2026-12-14, when checked on 2026-12-21 (day 7), then it is within the limit; given delivery on 2026-12-13 (day 8), then it is too late.
- **R12-a:** Given `QB-1001` line `F-102` with quantity 2, price 260, and delivery fee 150, when checked for an eligible refund, then the amount is 520, not 670.
- **R13-a:** Given an item line already refunded once, when checked or issued again, then it is ineligible and the amount is 0 for the check.
- **R14-a:** Given an eligible item, when the refund is issued, then the result reports success, amount, and `RF-0001`; the refund is listed.
- **R14-b:** Given a refused issue attempt followed by an eligible issue, when both complete, then the refused attempt reports an error and the accepted issue receives `RF-0001`.
- **R14-c:** Given eligibility that changes or a duplicate request, when issue is called, then all rules are checked again and an ineligible refund is refused.
- **R15-a:** Given a one-character or 200-character summary, valid category and priority, and either no order ID or existing `QB-1001`, when a ticket is created, then it succeeds and the saved ticket has the specified fields.
- **R15-b:** Given an empty or 201-character summary, or an unknown order ID, when a ticket is created, then it fails with an error and no ticket is added.
- **R16-a:** Given each of the six categories and four priorities, when used in otherwise valid tickets, then they are accepted; values outside either set are refused.
- **R17-a:** Given two successful ticket creations with a refused attempt between them, when IDs are returned, then they are `T-0001` and `T-0002` and the refused attempt uses no ID.
- **R18-a:** Given two new stores, when their ticket and refund lists are inspected, then all four lists are empty.
- **R18-b:** Given two stores, when one issues a refund and creates a ticket, then only that store's lists change and the other store's first successful IDs still start at `RF-0001` and `T-0001`.

## 5. Edge cases
- Unknown or malformed order IDs yield no order or refund eligibility, rather than a fabricated record.
- Notes may contain personal data or instruction-like text; lookup masks personal data and treats the rest as text.
- Refund boundaries include delivery day 0, fresh day 1/day 2, and other-category day 7/day 8.
- Refused refunds and tickets leave IDs and saved state unchanged.

## 6. Not included
- AI, LangChain tools, terminal chat, logs, approval flow, persistence across program runs, and real payment processing.
- Input/output chat guardrails, evaluation runner, and bonus triage; those belong to later stages. R5 masking is included here for reuse later.

## 7. Questions and client answers
| Question | Client's answer |
|---|---|
| What date is used for store rules? | 21 December 2026 for this project; the technical contract also permits an explicit store date. |
| Is staff approval part of this feature? | It is required around the Feature 2 agent tool (G8); Feature 1 implements the plain-Python refund decision and issue operation. |

## 8. Change log
- v1 (2026-12-21): checked R1–R18 against the brief and technical contract; no code or tests written.
- v2 (2026-12-21): implemented R1–R18 and verified all acceptance criteria with offline tests; awaiting manual review.
