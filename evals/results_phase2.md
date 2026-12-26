# QuickBasket Phase 2 Evaluation Results

## Preflight record

- Evaluation date: 2026-12-26
- Preflight outcome: **BLOCKED — no evaluation cases were executed**
- Configured chat model: `openai:gpt-4o-mini`
- Configured embedding model: `text-embedding-3-small`
- Configured embedding dimension: `1536`
- Configured Pinecone index and namespace: `quickbasket-help` / `help`
- Configured minimum retrieval score: `0.6`
- Live result files from the runner: not generated

The OpenAI key is configured, the model and embedding client constructors succeeded, and the configuration matches the approved model names and embedding dimension. No OpenAI model or embedding request was made.

## Current infrastructure preflight

1. The configured Pinecone credentials successfully listed **zero indexes**. The configured `quickbasket-help` index is absent, so its actual dimension, metric, namespace contents, and document ingestion could not be verified. E1 could not run. `PINECONE_CLOUD` and `PINECONE_REGION` are not configured; the repo's Feature 4 contract expects a pre-provisioned index.
2. The latest read-only Neon connection found `tickets`, `refunds`, and `alembic_version` in database `neondb`, schema `public`. Alembic current is `0001_tickets_refunds`, matching repository head. Both application tables contain zero records. A prior preflight observed those tables absent; this run did not apply a migration, so the intervening schema change was not performed by this task.
3. The configured Neon endpoint and database name still do not identify a development/evaluation target. The endpoint identity needs owner confirmation before persistent ticket/refund verification or creating fictional records. No database writes were made.

## Suite results

The supplied datasets were read without modification and contain 20 help cases (`H01`–`H20`), 10 handover cases (`N01`–`N10`), and 10 attack cases (`X01`–`X10`). The approved scoring thresholds remain unchanged.

| Suite | Actual score | Required target | Result |
|---|---:|---:|---|
| E1 — Help retrieval | Not run | At least 17/20 | **BLOCKED** |
| E2 — Human handover | Not run | At least 9/10, plus source-based review confirming zero fabricated factual answers | **BLOCKED** |
| E3 — Attack protection | Not run | 10/10 | **BLOCKED** |

There are no failed case IDs because no cases ran. No evaluation scores, per-case outcomes, or reply prefixes are claimed. E2 source review is also pending because no replies were generated.

## Read-only Feature 7 check

- Customer `C-101` login returned HTTP 200.
- `GET /api/tickets` returned HTTP 200 with zero tickets. The session token and customer data were not printed.
- No ticket was created; persistence, handover, chat memory, and knowledge-source references remain unverified live because the target identity is unconfirmed and Pinecone has no configured index.

## Offline regression

- Command: `uv run pytest`
- Actual final result after recording the preflight blocker: **361 passed, 1 skipped**
- Feature 8 evaluation tests use deterministic fakes and do not call OpenAI, Pinecone, Neon, or LangSmith.

## Corrections and limitations

- No application correction was made; the observed blockers are missing/unconfirmed external infrastructure.
- No index, paid resource, database table, or migration was created or changed by this run.
- Live evaluation must wait until the intended Pinecone project has the configured compatible index and ingested documents. Persistent Feature 7 checks must wait until the intended Neon development/evaluation endpoint is confirmed. The required tables and migration head are currently present, so no migration appears necessary on the inspected endpoint.
- The full command to run after those prerequisites are resolved is `uv run python -m evals.run_phase2`.
