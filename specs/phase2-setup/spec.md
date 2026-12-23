# Spec: Phase 2 Setup

- Feature: Phase 2 platform and configuration setup
- Status: Checked (setup implemented and verified locally; merge pending)

> This setup stage prepares the existing repository for Phase 2. It does not implement Phase 2 features.

## 1. Goal

Prepare QuickBasket's existing Phase 1 project for the approved Phase 2 technology stack while keeping Phase 1 contracts, business rules, privacy protections, and offline tests working. Establish dependency, environment, storage, vector-service, and repository-safety conventions before implementing Features 4–8.

## 2. User stories

- As a developer, I want the project configuration to name the approved Phase 2 providers and libraries so that later feature work uses a consistent stack.
- As a project owner, I want local credentials and persistent database files protected from Git so that setup does not expose secrets or local customer state.
- As a maintainer, I want setup tests to run offline so that installing and checking the project does not contact OpenAI, Pinecone, or Neon.

## 3. Rules and scope

### Existing Phase 1 requirements retained

- **S1–S8:** Preserve the Python/uv project, top-level `copilot/`, settings, offline fake model and tests; retain the existing setup-test and CI expectations.
- **R1–R18, R24–R29, L1–L8, G1–G12, R19–R23:** Phase 1 business, support, logging, guardrail, evaluation, and triage contracts remain unchanged. This setup must not change their public names, behavior, or supplied data.

### Phase 2 requirements prepared by this stage

- **X1–X5:** Retain the staff copilot while preparing the customer assistant, persisted records, ticket triage, and help-center data flow in the order defined by the Phase 2 brief.
- **K1–K8:** Prepare the knowledge-base dependencies and configuration for the supplied help pages, embeddings, vector storage, rebuild/search behavior, cutoff, and failure handling.
- **A1–A12:** Prepare the customer agent/backend dependencies and settings, while retaining session/privacy/logging requirements for later implementation.
- **T1–T13:** Prepare relational persistence and migration tooling for tickets/refunds, plus the later ticket-desk behavior. No ticket or refund application behavior is implemented in this setup stage.
- **G13–G18:** Preserve the Phase 2 prompt-injection, customer isolation, rate-limit, login-lock, refund-call-limit, and credential-protection requirements for later feature work.
- **E1–E3:** Preserve the named Phase 2 evaluation inputs and targets; setup tests do not run live evaluations.
- **P1–P7 (source technical document, adapted by approved stack):** Add the approved Phase 2 dependencies and settings; prepare configuration/fake seams and local paths; add at least three offline setup tests; preserve all Phase 1 tests.

### Approved technology substitutions

- Use OpenAI `gpt-4o-mini` and `text-embedding-3-small` with **1536** dimensions.
- Use Pinecone and its LangChain integration in place of the Phase 2 source document's Qdrant packages, API, variables, and commands.
- Use Neon PostgreSQL through SQLAlchemy 2.x, Alembic, and Psycopg 3 in place of the source document's SQLite persistence instructions.
- Keep LangChain 1.x, FastAPI/Pydantic, Next.js/TypeScript/Tailwind/shadcn, pytest, and uv.
- Preserve the Phase 1 OpenAI provider substitution already approved in this repository.

## 4. Acceptance criteria (Given / When / Then)

- **SET-1 (P1, S1):** Given the project dependency manifest is inspected, when setup is prepared, then it declares the existing Phase 1 dependencies plus the approved OpenAI/Pinecone, SQLAlchemy 2.x, Alembic, and Psycopg 3 packages, retains LangChain 1.x and FastAPI, and does not add Qdrant, SQLite-specific application packages, Gemini providers, or `langchain-community` for the Phase 2 stack.
- **SET-2 (P2, S3, G18):** Given a developer reads the committed `.env.example`, when Phase 2 settings are configured, then it contains placeholders or non-secret defaults for `OPENAI_API_KEY`, `MODEL`, `EMBEDDING_MODEL`, `EMBEDDING_DIM`, `PINECONE_API_KEY`, `PINECONE_INDEX`, `PINECONE_NAMESPACE`, `MIN_SCORE`, `DATABASE_URL`, and existing runtime settings; secret-valued entries are empty and the embedding dimension is 1536.
- **SET-3 (P2, G18):** Given the local `.env` may contain credentials, when repository ignore rules are checked, then `.env` and local database artifacts are ignored and no credential-bearing `.env` is tracked by Git.
- **SET-4 (P3, P4, S6):** Given Phase 2 configuration is read in an offline test with injected environment values and patched constructors, when model, embedding, vector, and database settings are resolved, then the approved provider/model/dimension and service settings are selected without opening a network connection or printing credential values.
- **SET-5 (P6, P7, S7):** Given setup tests run with external sockets blocked and fakes/mocks only, when `uv run pytest` executes, then at least three Phase 2 setup tests pass offline and all existing Phase 1 tests remain passing.
- **SET-6 (X1–X5, K1–K8, A1–A12, T1–T13, G13–G18, E1–E3):** Given setup changes are complete, when the repository is reviewed, then no Phase 2 feature behavior or source client requirement has been silently rewritten, supplied Phase 2 data/evaluation inputs remain unchanged, and the feature order and later requirements remain documented for their own specs.

## 5. Edge cases

- Missing or empty Pinecone, Neon, or OpenAI credentials must not cause setup tests to make a live request.
- A developer's ignored `.env` may contain local values; tests must use isolated environment values and must not print or capture secrets.
- `DATABASE_URL` must remain a placeholder in the tracked example; actual Neon credentials are local configuration only.
- Local databases, migration artifacts if generated locally, vector caches, logs, and frontend build outputs must not become tracked runtime state.
- Source Phase 2 docs name Qdrant, Gemini embeddings, and SQLite; this conflicts with the explicitly approved stack above. Implementation planning follows this spec's substitutions and leaves those source documents unchanged.
- The Phase 2 source document uses `FRONTEND_ORIGIN`; the current starter `.env.example` uses the same singular setting. Any additional allowed-origin behavior must follow the later API specification and must not be invented during setup.

## 6. Not included

- Knowledge ingestion/search, customer login or agent behavior, ticket desk, API endpoints, frontend behavior, migrations, vector index creation, or any other individual Phase 2 feature.
- Installing dependencies or calling OpenAI, Pinecone, or Neon during setup tests.
- Live Phase 2 evaluations, deployment, authentication beyond the source-specified later customer login, or bonus features.
- Editing `CLIENT-BRIEF-PHASE-2.md` or `TECH-REQUIREMENTS-PHASE-2.md` to hide the documented technology conflict.

## 7. Questions and client answers

| Question | Client's answer |
|---|---|
| Which provider and storage substitutions govern this setup when the Phase 2 technical document still specifies Gemini/Qdrant/SQLite? | Use OpenAI GPT-4o-mini, OpenAI text-embedding-3-small at 1536 dimensions, Pinecone, and Neon PostgreSQL as explicitly directed for this work. Keep source client documents unchanged and document the substitutions here. |

## 8. Acceptance-to-test mapping

| Criterion | Planned automated test |
|---|---|
| SET-1 | `test_SET1_phase2_dependencies_match_approved_stack` |
| SET-2 | `test_SET2_env_example_has_phase2_defaults_and_empty_secret_placeholders` |
| SET-3 | `test_SET3_env_and_local_database_paths_are_git_ignored` |
| SET-4 | `test_SET4_configuration_selects_approved_providers_without_network` |
| SET-5 | `test_SET5_setup_and_phase1_regression_tests_run_offline` |
| SET-6 | `test_SET6_setup_preserves_phase1_contracts_and_supplied_phase2_inputs` |

## 9. Change log

- v1 (2026-12-23): Initial Phase 2 setup specification; records the approved provider/vector/database substitutions and current source-document conflict.
