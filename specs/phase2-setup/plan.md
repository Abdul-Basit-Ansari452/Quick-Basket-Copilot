# Plan: Phase 2 Setup

- Spec: `specs/phase2-setup/spec.md`
- Status: Setup implementation complete and verified locally; merge pending

> This plan prepares setup boundaries only. It does not implement a Phase 2 feature.

## 1. Approach

Keep the existing uv-managed Python project and Phase 1 behavior. Align project metadata, lockfile, shared agent instructions, and environment examples with the explicitly approved Phase 2 stack. Configuration tests will patch provider/client constructors and block outbound sockets so setup verification remains offline. Retain supplied help/customer/evaluation files without edits.

## 2. Architecture and approved substitutions

```text
Python / uv
  existing LangChain 1.x + OpenAI chat model
  OpenAI embeddings (text-embedding-3-small, 1536)
       -> Pinecone (Pinecone SDK + LangChain integration)
  SQLAlchemy 2.x + Alembic + Psycopg 3
       -> Neon PostgreSQL through DATABASE_URL
  FastAPI / Pydantic <-> Next.js App Router frontend
```

The later feature specs must use Pinecone APIs and its namespace/index configuration, and PostgreSQL-compatible SQLAlchemy/Alembic migrations with Psycopg 3. They must not copy Qdrant, Gemini embedding, or SQLite assumptions from `TECH-REQUIREMENTS-PHASE-2.md`. The original client and technical documents remain untouched; the approved change is recorded in this setup spec.

## 3. Planned file changes

| File | Planned action | Purpose |
|---|---|---|
| `AGENTS.md` | Update | Add Phase 2 order, approved OpenAI/Pinecone/Neon substitutions, configuration/security guidance, and preserve Phase 1 contracts. |
| `pyproject.toml` | Review/update | Declare the minimum required runtime and test packages for the approved stack; retain Python and LangChain constraints and avoid obsolete Qdrant/Gemini additions. |
| `uv.lock` | Regenerate through uv after manifest approval | Lock the exact resolved graph consistently with `pyproject.toml`; do not edit lock data by hand. |
| `.env.example` | Review/update | Keep OpenAI chat/embedding, Pinecone, Neon, frontend, rate-limit, and existing tracing settings; all credential values empty/placeholders only. |
| `.gitignore` | Review/update | Ignore `.env`, database/local vector artifacts, logs, caches, and frontend generated output while allowing `.env.example`. |
| `copilot/config.py` | Changed by setup task 6 | Add environment readers and injectable constructors in the existing config module; never create models elsewhere. |
| `tests/test_setup_phase2.py` | RED tests committed; updated by setup task 6 | Offline setup tests listed below; fake factories keep service constructors offline. |
| `specs/phase2-setup/{spec,plan,tasks}.md` | Created now | SDD artifacts for setup only. |

### Configuration interfaces established by setup

| Function | Contract | Secret handling |
|---|---|---|
| `get_embeddings()` | Creates `OpenAIEmbeddings` for `text-embedding-3-small` with 1536 dimensions after validating the OpenAI key and embedding settings. Construction does not issue an embedding request. | API key is read by the SDK from the process environment and is never included in returned settings or validation messages. |
| `get_vector_client()` | Creates the installed Pinecone SDK `Pinecone(api_key=...)` client after validating the key, index name, and namespace. It does not select/index or make a request during construction. | Key is passed only to the SDK constructor; validation messages never include it. |
| `get_database_engine()` | Validates a `postgresql+psycopg://` database URL and returns a lazy SQLAlchemy engine. It does not connect. | URL is not included in errors or returned by `get_phase2_settings()`. |
| `get_phase2_settings()` | Returns validated non-secret embedding, Pinecone index/namespace, score cutoff, frontend origin, and message-limit values. | Deliberately excludes API keys and `DATABASE_URL`. |

## 4. Planned settings

Tracked `.env.example` should retain these values or empty placeholders, without credentials:

| Setting | Planned example | Purpose |
|---|---|---|
| `OPENAI_API_KEY` | empty | Backend-only chat and embedding credential. |
| `MODEL` | `openai:gpt-4o-mini` | Phase 1-compatible OpenAI chat model setting. |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | OpenAI embedding model. |
| `EMBEDDING_DIM` | `1536` | Required embedding dimension. |
| `PINECONE_API_KEY` | empty | Backend-only Pinecone credential. |
| `PINECONE_INDEX` | `quickbasket-help` | Index name. |
| `PINECONE_NAMESPACE` | `help` | Namespace. |
| `MIN_SCORE` | `0.6` | Search cutoff setting from the Phase 2 source settings, subject to feature specifications. |
| `DATABASE_URL` | empty | Local `.env` receives the Neon PostgreSQL connection string; no real value is tracked. |
| `STORE_TODAY`, `REQUESTS_PER_MINUTE`, LangSmith variables | retain current examples | Preserve Phase 1 runtime and opt-in tracing settings. |
| `FRONTEND_ORIGIN`, `MAX_MESSAGES_PER_10_MIN` | retain current values | Phase 2 backend settings from the source requirements. |

No password, token, API key, or real database URL may appear in tracked configuration.

## 5. Offline setup test plan

Tests must not construct clients that connect, call model APIs, use a real `.env`, or depend on credentials. Use monkeypatched constructors, environment overrides, filesystem checks, and socket blocking.

| Test name | Criterion | Planned checks |
|---|---|---|
| `test_SET1_phase2_dependencies_match_approved_stack` | SET-1 | Parse `pyproject.toml`; require compatible LangChain 1.x, `langchain-openai`, Pinecone integration/client, FastAPI, SQLAlchemy 2.x, Alembic, Psycopg 3, uv-managed test tooling; reject Phase 2 Qdrant/Gemini/SQLite dependencies. |
| `test_SET2_env_example_has_phase2_defaults_and_empty_secret_placeholders` | SET-2 | Parse `.env.example`; assert model/dimension and names; assert secret settings are empty and no key-like values are present. |
| `test_SET3_env_and_local_database_paths_are_git_ignored` | SET-3 | Inspect ignore patterns and use local git ignore checks for `.env`, database artifacts, and local vector data; assert `.env` is not tracked without displaying its contents. |
| `test_SET4_openai_embedding_configuration_uses_1536_dimensions`, `test_SET4_missing_or_invalid_embedding_configuration_fails_clearly` | SET-4 | Inject environment values, patch the OpenAI embeddings factory, assert the approved model/dimension, and check actionable validation errors without a live client. |
| `test_SET4_phase2_runtime_settings_are_read_and_validated`, `test_SET4_invalid_phase2_runtime_settings_fail_clearly` | SET-4 | Verify Pinecone index/namespace, minimum score, frontend origin, and message limit values plus invalid/missing setting errors. |
| `test_SET4_pinecone_configuration_uses_key_index_and_namespace_without_network`, `test_SET4_missing_pinecone_configuration_fails_clearly` | SET-4 | Patch the installed Pinecone SDK constructor, assert only a placeholder key is passed to it, and validate index/key configuration without network access. |
| `test_SET4_neon_database_configuration_uses_injected_url_without_connecting`, `test_SET4_missing_or_invalid_neon_database_url_fails_clearly` | SET-4 | Patch SQLAlchemy engine creation and verify a PostgreSQL/Psycopg URL is passed without opening a connection; check missing/unsupported URL errors. |
| `test_SET5_setup_and_phase1_regression_tests_run_offline` | SET-5 | Run the full Python suite with socket access blocked; assert at least three setup tests are collected and Phase 1 tests remain included. |
| `test_SET6_setup_preserves_phase1_contracts_and_supplied_phase2_inputs` | SET-6 | Assert protected Phase 1 dependency/contracts and supplied Phase 2 data/evaluation inputs are unchanged from the setup baseline or verify checksums captured before setup changes. |

## 6. Sequential implementation outline

1. Record baseline Git status and hashes for supplied Phase 2 data/evaluation inputs; inventory Phase 1 dependencies and environment settings.
2. Update shared `AGENTS.md` setup guidance with the approved technology substitutions and precedence over stale Phase 2 technical examples.
3. Reconcile `pyproject.toml`, `.env.example`, and `.gitignore`; add only approved packages and secret/local-artifact protections.
4. Resolve and validate `uv.lock` with uv; verify metadata without contacting services.
5. Write the setup RED tests for dependency/config/environment/ignore requirements using mocks and blocked network access.
6. Implement only the setup/configuration seams required by those tests (configuration remains in `copilot/config.py`); run setup and full regression suites.
7. Review files, secrets, data checksums, and Git status; update checklist and spec status only after all setup criteria pass.

## 7. Risks and controls

- **Source stack conflict:** The Phase 2 technical requirements mandate Qdrant/Gemini/SQLite. Explicit work instructions mandate OpenAI embeddings/Pinecone/Neon. This plan uses the latter and records the conflict without editing the source documents.
- **Credential exposure:** Keep actual values only in ignored `.env`; inspect tracked-file status and placeholders without printing `.env` contents.
- **Dependency drift:** Resolve lockfile from the approved manifest using uv; do not add `langchain-community`, Qdrant, Gemini embeddings, or redundant drivers.
- **Network during tests:** Patch client factories and block sockets in automated tests; no setup test contacts OpenAI, Pinecone, or Neon.
- **Phase 1 regression:** Run the complete existing offline test suite after each implementation task; no setup change alters business logic or public contracts.
- **Supplied artifacts:** Hash and compare source Phase 2 data/evaluation files; setup does not rewrite them.
- **Existing starter changes:** Current Phase 2 docs/data appear as untracked files and setup manifests/environment files as modified relative to the current Git baseline. Treat those as inputs to review, not as proof of completed/committed setup.

## 8. Conflicts requiring tracking

| Source | Conflict | Planning resolution |
|---|---|---|
| `TECH-REQUIREMENTS-PHASE-2.md` P1/P3 and sections 2–4 | Names `langchain-qdrant`, Qdrant client/configuration, Gemini embeddings, and Qdrant settings. | Explicit approved stack wins: Pinecone + `text-embedding-3-small` at 1536; preserve function behavior intent but specify Pinecone interfaces in feature specs. |
| `TECH-REQUIREMENTS-PHASE-2.md` X3/T1 | Calls for SQLite persistence and a SQLite DB path. | Explicit approved stack wins: Neon PostgreSQL, SQLAlchemy 2.x, Alembic, Psycopg 3. Update later storage contracts in feature specs without changing business rules. |
| `AGENTS.md` | Primarily documents Phase 1 paths/providers and does not describe Phase 2 stack. | Planned update will state the approved Phase 2 stack, source-document precedence for substitutions, and Phase 1 preservation. |
| Current `.env.example` vs Phase 1 settings | Phase 2 file carries new settings; existing OpenAI and LangSmith settings are also required. | Keep Phase 1 entries and add/retain approved Phase 2 placeholders; do not put secret values in the tracked example. |

## 9. Verified starter input baseline

Before setup implementation, the supplied Phase 2 inputs were inventoried and parsed without modifying them: 20 help Markdown pages, 25 customer records with customer ID/phone/order IDs, 20 help evaluation lines, 10 handover lines, and 10 attack lines. The sorted SHA-256 manifest over those 24 files is:

`14493091b9ad75ddc16b56e425e05cf582aeaaee4bb174a5d00b9c9fe5d8bde3`

To verify later, hash each relative path and file content using SHA-256, sort paths ordinally, serialize each row as `<relative-path> <file-sha256>` joined with LF, then SHA-256 the resulting UTF-8 manifest. Source client and technical requirement documents are retained verbatim.

