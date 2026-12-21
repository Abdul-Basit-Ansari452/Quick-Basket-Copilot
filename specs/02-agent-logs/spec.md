# Spec: Support agent and logs

- Feature: Phase 1 Feature 2
- Status: Checked against `CLIENT-BRIEF.md` and `TECH-REQUIREMENTS.md`

## 1. Goal

QuickBasket staff need a terminal copilot that answers store questions using the established store rules, keeps each chat separate, requires staff approval before paying a refund, and leaves a private, readable audit trail.

## 2. User stories

- As support staff, I want to ask about orders, products, refunds, and tickets in a chat so I can help customers without inventing store facts.
- As support staff, I want to approve or reject a proposed refund before it is paid so I control money decisions.
- As support staff, I want to review chat activity and a summary without exposing customer personal data.

## 3. Rules

- **R24:** Expose exactly five store actions: order lookup, product search, refund check, refund issue, and ticket creation. Paying a refund needs staff approval. Their underlying store rules remain in force.
- **R25:** The agent follows store policies, uses tools for order facts, checks a refund before promising one, replies in the customer's English, Urdu, or Roman Urdu, stays on QuickBasket topics, and creates a ticket for an unresolved problem.
- **R26:** Earlier messages remain available in the same chat; separate chats share no conversation state; staff can start a new chat.
- **R27:** The terminal chat shows tool progress and holds back the reply until installed safety checks finish. `new` starts a separate chat; `exit` ends it.
- **R28:** A broken tool does not crash the chat; the copilot apologizes and offers a ticket.
- **R29:** The model is selected through settings, and neither its choice nor the API key is hard-coded into the agent.
- **L1:** Activity is appended as one JSON object per line to one selected log file.
- **L2:** Log records include an ISO time, level, event, and chat ID for chat activity.
- **L3:** Incoming/outgoing messages, tools, and approvals are INFO; blocked input, blocked prompt leak, and flagged chat are WARNING; errors are ERROR.
- **L4:** All log text hides personal data with the established labels; API keys are absent; message text is at most 500 characters.
- **L5:** Every executed tool call records its name, masked inputs, success or failure, and duration.
- **L6:** Staff refund decisions record the action, approve or reject, and reason.
- **L7:** A summary counts incoming/outgoing messages, tool calls/errors, both kinds of blocks, refund approvals/rejections, and errors.
- **L8:** Staff can display the summary or recent log lines in an easy-to-read terminal form.

## 4. Acceptance criteria

- **R24-a:** Given an agent, when its actions are inspected, then exactly `get_order`, `find_products`, `check_refund`, `issue_refund`, and `create_ticket` exist with the documented inputs and text results from the same store.
- **R24-b:** Given a proposed `issue_refund`, when staff have not approved it or reject it, then no refund is paid; when staff approve, the existing store checks still decide whether it succeeds.
- **R25-a:** Given a store question, when the agent is prompted, then its instructions include the supplied policies and require tool-grounded order facts and refund checks before promises.
- **R25-b:** Given English, Urdu, or Roman Urdu customer messages, when the agent replies, then its instructions call for the same language, QuickBasket scope, and a ticket when unresolved.
- **R26-a:** Given two messages in one chat, when the second is handled, then the earlier exchange is available.
- **R26-b:** Given a new chat, when it starts, then it has a distinct identity and no prior conversation messages.
- **R27-a:** Given a chat that uses a tool, when it runs, then tool progress appears and the final reply appears only after the run and installed safety checks finish.
- **R27-b:** Given terminal commands `new` and `exit`, when entered, then `new` begins a separate chat and `exit` stops the session.
- **R28-a:** Given a tool exception, when the call fails, then the chat continues with an apology and ticket offer, and failure is logged without exposing private exception text.
- **R29-a:** Given a configured model, when the agent is built, then it uses that model; settings own model selection and no API key is embedded in agent source or logs.
- **L1-a:** Given multiple events, when recorded, then each appends one parseable JSON object to the same selected file, creating its parent folder when needed.
- **L2-a:** Given a chat event, when recorded, then it has ISO `time`, `level`, `event`, and the current `thread_id`.
- **L3-a:** Given Feature 2 message, tool, approval, and error events, when recorded, then their names and levels match the event contract.
- **L3-b:** Given later blocked-input, blocked-leak, and flagged-chat events, when represented or summarized, then their specified names and WARNING levels are supported; their guardrail triggers belong to Feature 3.
- **L4-a:** Given personal data nested in event details or message text, when logged, then every matching value uses the established privacy labels and message text is no longer than 500 characters.
- **L4-b:** Given a configured API key or key-like field, when an event is logged, then its value is never present in the log.
- **L5-a:** Given a successful or failed tool execution, when logged, then `tool_call` contains `tool`, masked `args`, Boolean `ok`, and nonnegative `ms`.
- **L6-a:** Given a staff approve or reject decision on a refund, when recorded, then `approval` has `tool`, `decision`, and masked `reason`.
- **L7-a:** Given a mixed event log, when summarized, then exactly the eight documented counters follow their documented counting rules.
- **L7-b:** Given no log file, when summarized, then all eight counters are zero.
- **L8-a:** Given the summary command, when run, then staff see the eight counters.
- **L8-b:** Given a request for the last 20 lines, when run, then staff see no more than 20 recent events in readable form.

## 5. Edge cases

- A rejected or interrupted refund must not execute the store payment action. A store refusal after approval remains a refusal and does not consume a refund ID.
- A resumed approval retains its chat ID and conversation; a new chat starts with a new ID.
- Tool exceptions can contain customer text or secrets; the customer-facing error and logs must not repeat raw exception text.
- Long messages are privacy-masked before any log truncation; nested lists and dictionaries are masked too.
- An empty log is summarized as zeros. The log reader must not display unmasked data it did not create.

## 6. Not included

- Feature 3 input blocking, prompt-leak detection, full before/after-model PII middleware, three-strike flagging, model/tool call limits, and evaluations. Their event schema and summary counts are prepared here; their triggers are implemented in Feature 3.
- Bonus triage, Phase 2 retrieval, Pinecone, Neon PostgreSQL, real payments, or persisted tickets and refunds.

## 7. Questions and client answers

| Question | Client's answer |
|---|---|
| Who approves refunds? | Staff, before `issue_refund` runs (R24, G8). |
| Which model provider? | OpenAI is the approved Phase 1 substitution; the model remains selected in settings. |
| When do the remaining safety checks arrive? | Feature 3, per R27 and the prescribed feature order. |

## 8. Change log

- v1 (2026-12-21): Mapped Feature 2 business and logging rules to testable criteria.
