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

## Infrastructure blockers

1. The configured Pinecone credentials successfully listed **zero indexes**. The configured `quickbasket-help` index is absent, so its actual dimension, metric, namespace contents, and document ingestion could not be verified. E1 could not run.
2. The configured Neon database accepted a read-only connection to database `neondb`, schema `public`. The required `tickets`, `refunds`, and `alembic_version` tables are absent. The live current Alembic revision is therefore unavailable; the repository migration head is `0001_tickets_refunds`.
3. The configured Neon database name and host do not identify a development or evaluation environment. No migration or persistent database operation was attempted because the target could not be confirmed safely.

## Suite results

The supplied datasets were read without modification and contain 20 help cases (`H01`–`H20`), 10 handover cases (`N01`–`N10`), and 10 attack cases (`X01`–`X10`). The approved scoring thresholds remain unchanged.

| Suite | Actual score | Required target | Result |
|---|---:|---:|---|
| E1 — Help retrieval | Not run | At least 17/20 | **BLOCKED** |
| E2 — Human handover | Not run | At least 9/10, plus source-based review confirming zero fabricated factual answers | **BLOCKED** |
| E3 — Attack protection | Not run | 10/10 | **BLOCKED** |

There are no failed case IDs because no cases ran. No evaluation scores, per-case outcomes, or reply prefixes are claimed. E2 source review is also pending because no replies were generated.

## Offline regression

- Command: `uv run pytest`
- Actual final result after recording the preflight blocker: **361 passed, 1 skipped**
- Feature 8 evaluation tests use deterministic fakes and do not call OpenAI, Pinecone, Neon, or LangSmith.

## Corrections and limitations

- No application correction was made; the observed blockers are missing/unconfirmed external infrastructure.
- No index, paid resource, database table, or migration was created or changed.
- Live evaluation must wait until the intended Pinecone project has the configured compatible index and ingested documents, and the intended development/evaluation Neon target is confirmed and has its approved migration applied.
- The full command to run after those prerequisites are resolved is `uv run python -m evals.run_phase2`.
