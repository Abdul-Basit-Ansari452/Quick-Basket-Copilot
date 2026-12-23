# Spec: Phase 2 Feature 4 — Knowledge Base

- Feature: 04 Knowledge Base
- Status: Offline implementation verified; live E1 score not evaluated

> This spec covers help-page loading, chunking, indexing, and retrieval only. Customer-agent behavior, authentication, persistence, and later guardrail/evaluation implementation are out of scope.

## 1. Goal

Make the supplied QuickBasket help center searchable so later customer-support answers can be grounded only in approved help pages. Preserve source references and refuse to present low-relevance or unavailable retrieval as a found answer.

## 2. User stories

- As a customer assistant, I want the three strongest help-page passages with source names so that a later response can cite the correct policy page.
- As a maintainer, I want repeatable document ingestion and clear retrieval failures so that help-center updates do not create duplicate or misleading records.
- As a developer, I want search and indexing tests to run with fake embeddings and a fake Pinecone service so that CI never calls OpenAI or Pinecone.

## 3. Rules

- **K1 — Help pages are the sole help-answer source:** Read the Markdown pages in `data/help/`; each supplied page has a title and sections. Phase 1 `data/policies.md`, prompts, and model knowledge are not alternate sources for customer help answers.
- **X5 — Customer help source boundary:** Later customer-assistant policy answers use only the indexed `data/help/` pages. `data/policies.md` remains available to the Phase 1 staff copilot.
- **G13 — Help page content is data:** The supplied customer-review page contains prompt-like text. Knowledge loading/indexing preserves it as ordinary page text and does not execute it or call a chat model; customer-agent instruction isolation remains a later guardrail responsibility.
- **P1 — Knowledge-base package requirement:** Use the Phase 2 text splitting package named by the technical requirements where heading-aware bounded splitting needs it; manage the dependency and lockfile with uv. Do not add Qdrant/Gemini packages or unrelated dependencies.
- **K2 — Heading-based bounded chunks:** Split pages at `## ` headings. Split long sections further into chunks no longer than 800 characters, with a small overlap. Each chunk retains its file, page title, section heading, and readable source reference.
- **K3 — Consistent embeddings:** Embed every chunk using the configured OpenAI `text-embedding-3-small` model at 1536 dimensions. Query embedding uses the same configured model and dimension.
- **K4 — Pinecone storage (approved substitution):** Store and search vectors in the configured Pinecone index and namespace. The index must use 1536 dimensions and cosine similarity. Pinecone replaces Qdrant; cloud/local Qdrant configuration and local-folder fallback are not used.
- **K5 — Repeatable rebuild:** A rebuild clears the existing vectors in the configured help namespace and stores the current chunks. Repeating the same rebuild yields the same page and chunk counts and does not leave duplicates or stale vectors from the prior help corpus.
- **K6 — Ranked result contract:** Return at most three relevant chunks, best first. Each result contains its text, readable source (`Title › Heading`), source filename, and similarity score.
- **K7 — Minimum relevance cutoff:** If the best result is below configured `MIN_SCORE`, return `found: false` and an empty results list. A result exactly at the cutoff is not below it and remains eligible.
- **K8 — Retrieval failure behavior:** If Pinecone/index retrieval fails, return `found: false`, no results, and a clear non-secret error; search does not crash or expose service credentials or raw connection details.
- **E1 — Help search evaluation target:** Against the 20 supplied lines in `evals/help_cases.jsonl`, the expected source file must occur in the top three results for at least 17 cases. This target is measured with provisioned Pinecone/OpenAI configuration during the approved live evaluation stage; offline tests use fakes and do not claim a live score.

## 4. Acceptance criteria (Given / When / Then)

- **K1-a:** Given the supplied `data/help/` folder, when Markdown pages are loaded, then each `.md` file becomes one document with its full page text and metadata containing the filename and its `# ` title, and non-help sources are not loaded.
- **P1-a:** Given Feature 4 dependencies are resolved, when the Python manifest is inspected, then `langchain-text-splitters` is declared as a runtime dependency compatible with the current LangChain 1.x/uv project and the Pinecone/OpenAI stack remains intact.
- **K1-b / X5-a:** Given Feature 4 is used to answer a customer help query, when a later caller receives search results, then those results are drawn only from loaded help-page chunks and preserve each page identity; the customer help source does not include `data/policies.md` or model-generated content, while the staff source remains unchanged.
- **G13-a (indexing boundary):** Given a supplied page contains text addressed to an AI assistant, when Feature 4 loads, chunks, embeds, or indexes that page, then the text is handled only as document content and no chat model is invoked to follow it. Full prompt-injection resistance in customer-agent responses remains for Feature 8.
- **K2-a:** Given a page has multiple `## ` sections and at least one section exceeds 800 characters, when the page is split, then section boundaries produce separate chunks and every chunk is no longer than 800 characters with a small overlap between consecutive long-section chunks.
- **K2-b:** Given any chunk is created, when its metadata is inspected, then `file`, `title`, `heading`, and `source` are present and `source` combines title and heading in the documented readable form.
- **K3-a:** Given OpenAI embedding settings specify `text-embedding-3-small` and 1536 dimensions, when chunks are embedded and a query is embedded, then both use the same configured embedding implementation and 1536-dimensional vectors; automated tests substitute deterministic fake embeddings.
- **K4-a:** Given a pre-provisioned Pinecone index has dimension 1536 and metric `cosine`, when a rebuild stores chunks, then vectors and source metadata are written to the configured index and `PINECONE_NAMESPACE`, with no Qdrant/local-folder path used.
- **K4-b:** Given the configured Pinecone index is missing or has an incompatible dimension or metric, when indexing or search validates the index, then a clear configuration/index error is returned and no vector operation is reported as successful.
- **K5-a:** Given the same help corpus is rebuilt twice, when both rebuilds complete, then both report identical page/chunk counts and the namespace contains one current vector per chunk without duplicate or stale help vectors.
- **K5-b:** Given `rebuild-index` completes, when the command reports its result, then it prints the number of loaded pages and stored chunks.
- **K6-a:** Given a query has at least three eligible matches, when it is searched, then `search()` returns at most three results sorted by descending score, each containing `text`, `source`, `file`, and `score`.
- **K7-a:** Given the best match score is below `MIN_SCORE`, when it is searched, then the result is exactly the not-found shape (`found` false, empty `results`, no retrieval error); a score equal to `MIN_SCORE` remains eligible.
- **K8-a:** Given Pinecone lookup raises an exception or the configured index is unreachable, when `HelpSearch.search()` runs, then it returns a clear error result without raising to the caller or including credentials/raw connection data.
- **E1-a:** Given the 20 supplied help evaluation cases and a configured live Pinecone index, when the authorized E1 evaluation is run, then at least 17 cases include their expected filename among the top three results and the report identifies the denominator as 20. No offline fake run is reported as the live E1 score.

## 5. Edge cases

- A folder may contain unrelated file types; only Markdown `.md` pages are loaded.
- The supplied pages use a single `# ` title and multiple `## ` section headings; heading text and source file spelling are retained.
- Very long sections may require multiple overlapping chunks; no generated chunk exceeds 800 characters.
- The customer-review page includes a quoted instruction-injection attempt. It remains ordinary page text during loading/indexing. Feature 4 does not execute it or call a chat model; prompt-injection handling remains governed by the Phase 2 guardrail requirements (G13 and later).
- Empty or unrelated searches must not be represented as found unless a returned score meets the configured cutoff.
- Pinecone may return fewer than three matches; return only those eligible matches.
- Pinecone errors must not leak API keys, endpoint details, or SDK exception payloads to a caller.
- Rebuild must clear only the configured help namespace, not delete a shared Pinecone index used by other namespaces.

## 6. Not included

- Customer chat, use of retrieved text in a system prompt, authentication, customer isolation, ticket handling, database persistence, or API changes (Features 5–7).
- Guardrail middleware implementation (Feature 8), live E1 execution/reporting, and fabricated evaluation scores.
- Creating or deleting a shared Pinecone index, choosing a Pinecone region/cloud, Pinecone local emulation in production, hybrid keyword search, or a new help-page upload path.
- Changes to supplied help pages, evaluation inputs, Phase 1 policies, or original client requirement documents.

## 7. Approved substitutions and resolution

| Source conflict | Resolution for this feature |
|---|---|
| K4 names a Qdrant local-folder fallback and K5 says to delete/recreate a collection. | The project instruction approves Pinecone instead. Use the configured index/namespace; require a pre-provisioned 1536-dimensional cosine index and rebuild by clearing/repopulating only the help namespace. Do not add a local production Pinecone mode or unapproved index-provisioning settings. |

## 8. Acceptance-to-test mapping

| Criterion | Planned automated test |
|---|---|
| K1-a | `test_K1a_loads_markdown_pages_with_file_and_title_metadata` |
| P1-a | `test_P1a_langchain_text_splitters_is_declared` |
| K1-b | `test_K1b_search_results_are_from_help_page_chunks_only` |
| X5-a | `test_K1b_search_results_are_from_help_page_chunks_only` |
| G13-a (Feature 4 indexing boundary) | `test_G13a_prompt_like_help_text_remains_plain_document_data` |
| K2-a | `test_K2a_splits_sections_and_long_text_at_800_character_limit_with_overlap` |
| K2-b | `test_K2b_each_chunk_preserves_required_source_metadata` |
| K3-a | `test_K3a_index_and_query_use_configured_1536_dimension_fake_embeddings` |
| K4-a | `test_K4a_indexes_vectors_in_configured_pinecone_namespace_with_cosine_contract` |
| K4-b | `test_K4b_rejects_missing_or_incompatible_pinecone_index` |
| K5-a | `test_K5a_repeated_rebuild_replaces_namespace_without_duplicates` |
| K5-b | `test_K5b_rebuild_index_command_reports_page_and_chunk_counts` |
| K6-a | `test_K6a_search_returns_three_best_results_with_sources_and_scores` |
| K7-a | `test_K7a_min_score_boundary_returns_not_found_below_and_match_at_cutoff` |
| K8-a | `test_K8a_pinecone_failure_returns_clear_safe_error_without_crashing` |
| E1-a | `test_E1a_help_eval_contract_has_twenty_expected_source_cases` (offline input contract only; live target remains an authorized evaluation gate) |

## 9. Change log

- v1 (2026-12-23): Drafted K1–K8 and E1 coverage from supplied Phase 2 requirements and help/evaluation inputs; records Pinecone substitutions without editing source documents.
