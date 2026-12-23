# Tasks: Phase 2 Feature 4 — Knowledge Base

- Spec: `specs/04-knowledge-base/spec.md`
- Plan: `specs/04-knowledge-base/plan.md`
- Status: Offline implementation complete; live E1 evaluation remains unrun

> Work sequentially. Write each criterion test before its implementation. Use fake embeddings and fake/mocked Pinecone only. Preserve Phase 1 behavior and all supplied help/evaluation files. Do not run live E1 during offline implementation.

- [x] 1 (P1): Add an offline manifest test for `langchain-text-splitters`. | Files: `tests/test_knowledge.py` | Done when: the test failed because the dependency was absent and made no network requests; captured in RED commit `4f18420`.
- [x] 2 (P1): Add `langchain-text-splitters` using uv and verify its lock resolution and Phase 1 regression. | Files: `pyproject.toml`, `uv.lock` | Done when: `uv sync` succeeded; the P1 test passed; 229 prior tests passed (remaining 15 failures are expected Feature 4 RED tests).
- [x] 3 (K1, X5, G13 boundary): Add RED tests for loading every Markdown help page with exact `file` and `title` metadata, help-only result identity, and prompt-like text remaining data. | Files: `tests/test_knowledge.py` | Done when: tests exposed missing knowledge-layer behavior; captured in RED commit `4f18420`.
- [x] 4 (K1, X5, G13 boundary): Implement `load_help_pages(folder="data/help")`. | Files: `copilot/knowledge.py`, `tests/test_knowledge.py` | Done when: one Document is produced per Markdown page with source metadata; missing folders return an empty list; focused tests pass.
- [x] 5 (K2): Add RED tests for `## ` boundaries, 800-character cap, small overlap, and chunk metadata. | Files: `tests/test_knowledge.py` | Done when: tests exposed missing chunking behavior in RED commit `4f18420`; supplied pages were unchanged.
- [x] 6 (K2): Implement `split_pages(pages, max_chars=800)`. | Files: `copilot/knowledge.py`, `tests/test_knowledge.py` | Done when: focused K2 and G13 tests pass; chunks retain the 800-character cap and metadata.
- [x] 7 (K3): Add RED tests for configured embedding model/dimension and shared injected embedding instance. | Files: `tests/test_knowledge.py` | Done when: fake-only tests captured the absent embedding/index seam in RED commit `4f18420`.
- [x] 8 (K3): Add deterministic 1536-dimensional fake embeddings and wire the injected embedding object. | Files: `tests/fakes.py`, `copilot/knowledge.py`, `tests/test_knowledge.py` | Done when: focused K3 test passes; one injected fake serves document and query embedding calls at 1536 dimensions without network use.
- [x] 9 (K4): Add RED tests for Pinecone index/namespace, cosine metric, 1536 dimensions, and incompatible index errors. | Files: `tests/test_knowledge.py` | Done when: fake Pinecone contract tests were added in RED commit `4f18420` and updated to mirror the SDK description API.
- [x] 10 (K4): Implement Pinecone index validation and namespace-scoped chunk storage. | Files: `copilot/knowledge.py`, `tests/test_knowledge.py` | Done when: all four focused K4 cases pass for namespace, vectors, dimension, cosine metric, and missing index.
- [x] 11 (K5): Add RED tests for repeated rebuild, stable counts, namespace replacement, and stale/duplicate removal. | Files: `tests/test_knowledge.py` | Done when: repeated-build coverage was added in RED commit `4f18420` and fails on absent implementation.
- [x] 12 (K5): Implement `build_index(...)` with deterministic IDs and help-namespace replacement. | Files: `copilot/knowledge.py`, `tests/test_knowledge.py` | Done when: the focused repeated-rebuild test passes with equal counts, stable IDs, and help-namespace-only deletion.
- [x] 13 (K6, K7): Add RED tests for result shape, descending score, top-three cap, and cutoff boundaries. | Files: `tests/test_knowledge.py` | Done when: named fake-match criteria were included in RED commit `4f18420`.
- [x] 14 (K6, K7): Implement `HelpSearch.search(query)` ranking, projection, namespace query, and cutoff. | Files: `copilot/knowledge.py`, `tests/test_knowledge.py` | Done when: focused tests pass for help-only source identities, source citations, descending top-three results, below-cutoff not-found, and exact-cutoff inclusion.
- [x] 15 (K8): Add RED tests for unavailable index and safe retrieval failure output. | Files: `tests/test_knowledge.py` | Done when: offline SDK failure and missing-help-folder cases were added in RED commit `4f18420`.
- [x] 16 (K8): Implement safe retrieval failure conversion. | Files: `copilot/knowledge.py`, `tests/test_knowledge.py` | Done when: K8 tests pass for Pinecone exceptions, missing folder, and unavailable index without leaking provider details.
- [x] 17 (K5-b, E1): Add `rebuild-index` CLI wiring and offline E1 contract coverage for the 20 unchanged cases. | Files: `copilot/cli.py`, `tests/test_knowledge.py` | Done when: all 18 knowledge tests pass; CLI prints actual returned counts and supplied E1 inputs remain read-only.
- [x] 18 (K1–K8, E1, S7): Run the full offline suite, verify Phase 1 regression, compare supplied-input hash, document the manual Pinecone prerequisite and E1 gate. | Files: tests and specs | Done when: `uv sync` succeeded, all 246 offline tests passed, supplied help/evaluation inputs are unchanged, and no live score is fabricated.
- [x] Final: Review the changes and set status to Checked only after implementation-time verification. | Files: `spec.md`, `plan.md`, `tasks.md` | Done when: checklist reflects offline-verified state and E1 remains explicitly unreported until authorized.

## Criterion-to-task and test map

| Criterion | Task(s) | Test |
|---|---:|---|
| P1-a | 1–2 | `test_P1a_langchain_text_splitters_is_declared` |
| K1-a | 3–4 | `test_K1a_loads_markdown_pages_with_file_and_title_metadata` |
| K1-b | 3–4, 13–14 | `test_K1b_search_results_are_from_help_page_chunks_only` |
| X5-a | 3–4, 13–14 | `test_K1b_search_results_are_from_help_page_chunks_only` |
| G13-a (Feature 4 indexing boundary only) | 3–4, 7–8 | `test_G13a_prompt_like_help_text_remains_plain_document_data` |
| K2-a | 5–6 | `test_K2a_splits_sections_and_long_text_at_800_character_limit_with_overlap` |
| K2-b | 5–6 | `test_K2b_each_chunk_preserves_required_source_metadata` |
| K3-a | 7–8 | `test_K3a_index_and_query_use_configured_1536_dimension_fake_embeddings` |
| K4-a | 9–10 | `test_K4a_indexes_vectors_in_configured_pinecone_namespace_with_cosine_contract` |
| K4-b | 9–10 | `test_K4b_rejects_missing_or_incompatible_pinecone_index` |
| K5-a | 11–12 | `test_K5a_repeated_rebuild_replaces_namespace_without_duplicates` |
| K5-b | 17 | `test_K5b_rebuild_index_command_reports_page_and_chunk_counts` |
| K6-a | 13–14 | `test_K6a_search_returns_three_best_results_with_sources_and_scores` |
| K7-a | 13–14 | `test_K7a_min_score_boundary_returns_not_found_below_and_match_at_cutoff` |
| K8-a | 15–16 | `test_K8a_pinecone_failure_returns_clear_safe_error_without_crashing` |
| E1-a | 17–18 | `test_E1a_help_eval_contract_has_twenty_expected_source_cases` plus authorized live evaluation for the 17/20 target |
