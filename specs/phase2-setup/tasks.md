# Tasks: Phase 2 Setup

- Spec: `specs/phase2-setup/spec.md`
- Plan: `specs/phase2-setup/plan.md`
- Status: Planning only; no implementation or tests started

> Execute one task at a time. Write or update the named offline criterion tests before configuration implementation. Do not alter Phase 1 business rules, supplied datasets, or source client documents.

- [x] 1 (S1–S8, X1–X5): Capture setup baseline, inspect Phase 1 contracts and Phase 2 starter files, and record hashes of supplied help/customer/evaluation inputs. | Files: `AGENTS.md`, `CLIENT-BRIEF-PHASE-2.md`, `TECH-REQUIREMENTS-PHASE-2.md`, `data/help/`, `data/customers.json`, `evals/*phase2*` | Done: verified 20 Markdown help pages, 25 customer records, and valid JSONL counts of 20 help cases, 10 handover cases, and 10 attack cases; baseline hash manifest SHA-256 is recorded in the plan; original brief files were not edited.
- [x] 2 (P1, S1): Update `AGENTS.md` with Phase 2 work order, OpenAI embedding, Pinecone, Neon/PostgreSQL and migration tooling guidance, while retaining Phase 1 rules. | Files: `AGENTS.md` | Done: added Phase 2 feature order, approved stack/substitution precedence, offline test and credential rules, and supplied-data protections; retained prior safety, SDD/TDD, and Phase 1 instructions.
- [x] 3 (P1, P2, S3, G18): Reconcile dependencies, environment placeholders, and ignore rules with approved stack. | Files: `pyproject.toml`, `.env.example`, `.gitignore` | Done: verified approved dependencies and settings; preserved both Phase 1 `FRONTEND_ALLOWED_ORIGINS` and Phase 2 `FRONTEND_ORIGIN`; credential placeholders are empty, `.env` and database artifacts are ignored, and SET-1/2/3 pass.
- [x] 4 (P1): Regenerate and validate the uv lockfile from the approved dependency manifest. | Files: `uv.lock` | Done: `uv sync` completed and `uv lock --check` passed; resolved versions include langchain-openai 1.8.11, langchain-pinecone 0.3.0, pinecone 8.1.2, SQLAlchemy 2.1.10, Alembic 1.20.1, and Psycopg 3.3.10; no service calls were made.
- [x] 5 (P2–P5, S3, S6, G18): Add offline setup tests for manifest, environment placeholders, ignore policy, and mocked configuration selection. | Files: `tests/test_setup_phase2.py`, `specs/phase2-setup/plan.md` | Done: setup tests cover SET-1 through SET-4, including 1536-dimension OpenAI embeddings, Pinecone API key/index/namespace, Neon PostgreSQL URL, minimum score, frontend origin, message-rate setting, and missing/invalid configuration; provider constructors are mocked and no test performs network calls. The Pinecone mock follows the installed SDK signature. RED check: 4 passed and 15 expected missing-configuration failures.
- [x] 6 (P3, P4): Implement only the settings and injectable constructor seams needed for approved OpenAI, Pinecone, and Neon configuration. | Files: `copilot/config.py`, `tests/test_setup_phase2.py`, `specs/phase2-setup/plan.md` | Done: added validated embedding, Pinecone client, Neon engine, and non-secret runtime-settings factories; malformed required values return actionable errors without echoing credentials; mocked setup tests pass; complete suite reported 228 passed.
- [x] 7 (P6, P7, S7): Run the complete offline suite and verify Phase 1 regression compatibility. | Files: `tests/`, `specs/phase2-setup/tasks.md` | Done: `uv run pytest` reported 228 passed, including all Phase 1 tests and 20 Phase 2 setup test cases; setup factories were mocked and no tests contacted external services.
- [ ] 8 (X1–X5, K1–K8, A1–A12, T1–T13, G13–G18, E1–E3): Review requirement mapping, supplied-file hashes, secrets, tracked files, and setup diff; record completion only for criteria actually satisfied. | Files: `specs/phase2-setup/spec.md`, `specs/phase2-setup/plan.md`, `specs/phase2-setup/tasks.md`, repository status | Done when: Phase 1 is preserved, supplied inputs are unchanged, no credentials are tracked, all setup tests pass, and setup documentation is accurate.
- [ ] Final: Run `uv run pytest`, inspect `git diff` and `git status`, then set spec status to Done only after all setup acceptance criteria pass. | Files: all setup files | Done when: offline suite is green, no live service was contacted, and the checklist accurately records verified outcomes.

## Criterion-to-task map

| Criterion | Task(s) | Test |
|---|---:|---|
| SET-1 | 3, 4, 5 | `test_SET1_phase2_dependencies_match_approved_stack` |
| SET-2 | 3, 5 | `test_SET2_env_example_has_phase2_defaults_and_empty_secret_placeholders` |
| SET-3 | 3, 5, 8 | `test_SET3_env_and_local_database_paths_are_git_ignored` |
| SET-4 | 5, 6 | OpenAI embedding, runtime-settings, Pinecone, and Neon positive tests listed in `specs/phase2-setup/plan.md`, plus parameterized invalid-setting tests |
| SET-5 | 5, 7, Final | `test_SET5_setup_and_phase1_regression_tests_run_offline` |
| SET-6 | 1, 7, 8 | `test_SET6_setup_preserves_phase1_contracts_and_supplied_phase2_inputs` |
