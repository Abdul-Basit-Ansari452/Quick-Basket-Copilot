# Plan: Phase 2 Feature 4 — Knowledge Base

- Spec: `specs/04-knowledge-base/spec.md`
- Status: Offline implementation verified; no live Pinecone ingestion/query performed

> The plan changes the vector-service implementation to the approved Pinecone stack while retaining the technical document's public helper names and result shapes wherever possible.

## 1. Approach

Load only supplied Markdown pages and extract their title/section structure. Use `langchain-text-splitters` for bounded overlapping splitting within each heading section, retaining source metadata. Use the existing `copilot.config.get_embeddings()` and `get_vector_client()` factories; pass their instances into an indexing/search layer rather than creating models or clients elsewhere. Rebuild the configured Pinecone help namespace idempotently, then query it with the same OpenAI embedding instance and filter by `MIN_SCORE`.

## 2. Architecture

```text
data/help/*.md
      |
      v
load_help_pages -> split_pages (<= 800 chars, small overlap)
      |                        metadata: file/title/heading/source
      +----------------------------+
                                   v
copilot.config.get_embeddings() -> OpenAI text-embedding-3-small (1536)
copilot.config.get_vector_client() -> Pinecone SDK
                                   |
         PineconeVectorStore / index (1536, cosine)
                  configured namespace (PINECONE_NAMESPACE)
                                   |
                     HelpSearch.search(query)
                                   v
       <=3 ranked results -> MIN_SCORE -> found/results/error contract
```

The Pinecone index is a cloud resource and must already exist with dimension 1536 and metric `cosine`. Configuration currently supplies index and namespace, not Pinecone cloud/region/index-creation details; setup therefore leaves index provisioning to a manual prerequisite and Feature 4 does not delete/create a shared index. `build_index` clears only the configured namespace and upserts the current corpus. This is the Pinecone equivalent for repeatable rebuilds; the source Qdrant local-folder fallback has no production Pinecone equivalent.

## 3. Proposed functions and contracts

| Function | Input | Output | Rules |
|---|---|---|---|
| `load_help_pages(folder="data/help")` | Folder path | One LangChain `Document` per `.md`; `page_content` is the source text; metadata has `file`, `title`. | K1 |
| `split_pages(pages, max_chars=800)` | Loaded Documents | Chunk Documents, split first at `## ` headings and then at size with small overlap; metadata has `file`, `title`, `heading`, `source`. | K2 |
| `build_index(client, embeddings, collection="quickbasket_help", folder="data/help")` | Injected Pinecone SDK client, embedding object, index name, help folder | `{"pages": int, "chunks": int}` | Retain the source signature/default. The CLI passes configured `PINECONE_INDEX` explicitly; validate index dimension/metric, clear configured namespace, embed chunks, and upsert stable IDs/metadata. Namespace comes from `PINECONE_NAMESPACE`. | K3–K5 |
| `HelpSearch(client, embeddings, collection="quickbasket_help", min_score=0.6)` | Injected Pinecone client and same embedding object; index and cutoff | Search object | Retain source signature/default. Feature assembly passes configured `PINECONE_INDEX` and `MIN_SCORE`; namespace comes from Phase 2 settings. No model or client construction in this class. | K3–K8 |
| `HelpSearch.search(query)` | Query text | `{"found": bool, "results": [{"text", "source", "file", "score"}], "error": str or None}` | Query uses the same configured embedding object, sorts descending, caps results at three, and applies `MIN_SCORE`; catches retrieval failures and returns a safe error. | K3, K6–K8 |

Stable IDs are derived deterministically from each chunk's source identity and content. Before upsert, clear only the configured namespace so content edits cannot leave obsolete help chunks. Retain chunk text and source metadata in Pinecone metadata for retrieval; do not add customer data or generated answers.

## 4. Pinecone and embedding configuration

- Reuse `EMBEDDING_MODEL=text-embedding-3-small` and `EMBEDDING_DIM=1536`, plus `PINECONE_API_KEY`, `PINECONE_INDEX`, `PINECONE_NAMESPACE`, and `MIN_SCORE` from setup configuration.
- Pinecone index metric is `cosine`. Verify index dimension and metric when the index is accessed; fail clearly if it is incompatible.
- Use the same embedding object passed to `build_index` and `HelpSearch`. Production construction comes from `copilot.config`; tests inject a deterministic 1536-dimensional fake.
- No Qdrant settings/client/fallback are used. No Pinecone credentials are placed in documents, errors, results, or frontend-accessible data.
- No automatic index creation is planned because a Pinecone index's cloud/region configuration is not specified by the approved environment contract. A pre-provisioned index is a manual prerequisite.

## 5. Files

| File | New or changed | Purpose |
|---|---|---|
| `copilot/knowledge.py` | New | Markdown loading, heading-aware chunking, Pinecone indexing, `HelpSearch` query and cutoff/error behavior. |
| `pyproject.toml`, `uv.lock` | Changed | Add the technical-requirements dependency `langchain-text-splitters` with uv; preserve the existing OpenAI/Pinecone stack. |
| `copilot/config.py` | Reused | Existing Phase 2 embedding/Pinecone/settings factories; do not create models elsewhere. |
| `copilot/cli.py` | Changed | Add only the required `rebuild-index` command and page/chunk count output. |
| `tests/fakes.py` | Changed | Add a deterministic fake embedding helper sized 1536 for the approved model dimension; retain existing fake chat model. |
| `tests/test_knowledge.py` | New | Offline K1–K8 tests with fake embeddings and fake/mocked Pinecone index/client. |
| `evals/help_cases.jsonl` | Read only | Existing 20 E1 cases; never modify. |
| `specs/04-knowledge-base/*` | New | SDD artifacts for Feature 4. |

## 6. Test plan

All test cases use only supplied fictional pages, deterministic local embeddings, and a fake Pinecone index/client. Patch constructor/network seams and fail tests if a socket is opened. None calls OpenAI, Pinecone Cloud, Neon, LangSmith, or a live evaluation.

The P1 dependency criterion is verified by inspecting the manifest and lock resolution offline; no network service is contacted by tests.

| Test name | Criterion | Checks |
|---|---|---|
| `test_K1a_loads_markdown_pages_with_file_and_title_metadata` | K1-a | Every supplied Markdown page loads once with exact filename/title metadata. |
| `test_K1b_search_results_are_from_help_page_chunks_only` | K1-b | Search result files and text correspond only to loaded help chunks. |
| `test_G13a_prompt_like_help_text_remains_plain_document_data` | G13-a indexing boundary | Customer-review prompt-like text remains document text through fake indexing; indexing invokes no chat model. Full customer-agent guardrail enforcement is later. |
| `test_K2a_splits_sections_and_long_text_at_800_character_limit_with_overlap` | K2-a | Section separation, character maximum, and overlap across long-section chunks. |
| `test_K2b_each_chunk_preserves_required_source_metadata` | K2-b | `file`, `title`, `heading`, and `source` are retained, including Roman Urdu section labels. |
| `test_K3a_index_and_query_use_configured_1536_dimension_fake_embeddings` | K3-a | Same injected fake embeddings instance serves document and query methods; vectors have dimension 1536. |
| `test_K4a_indexes_vectors_in_configured_pinecone_namespace_with_cosine_contract` | K4-a | Fake index metadata, dimension, cosine metric, namespace, and stored chunk metadata. |
| `test_K4b_rejects_missing_or_incompatible_pinecone_index` | K4-b | Missing index, wrong dimension, and wrong metric fail clearly without a false success result. |
| `test_K5a_repeated_rebuild_replaces_namespace_without_duplicates` | K5-a | Run rebuild twice against fake Pinecone and compare counts and stored IDs/content. |
| `test_K5b_rebuild_index_command_reports_page_and_chunk_counts` | K5-b | Mock configured factories and assert the CLI prints actual returned page/chunk counts. |
| `test_K6a_search_returns_three_best_results_with_sources_and_scores` | K6-a | Rank ordering, output shape, and top-three cap. |
| `test_K7a_min_score_boundary_returns_not_found_below_and_match_at_cutoff` | K7-a | Below-cutoff result is empty/not found; equal-to-cutoff match is retained. |
| `test_K8a_pinecone_failure_returns_clear_safe_error_without_crashing` | K8-a | SDK exception is converted to an error result with no exception text/credential exposure. |
| `test_E1a_help_eval_contract_has_twenty_expected_source_cases` | E1-a | Validate all 20 unchanged case records and expected-file fields offline. This does not establish the live 17/20 result. |
| `test_K5b_rebuild_index_command_reports_page_and_chunk_counts` | K5-b | Mock configured factories and verify reported page/chunk counts. |

At least eight automated tests are planned; each K criterion has a named test. E1's live 17/20 target remains a separate evaluation gate and must not be inferred from the fake contract test.

## 7. Sequential task breakdown

The ordered RED, implementation, verification, and commit tasks are tracked in `specs/04-knowledge-base/tasks.md` (Tasks 1–18). This plan follows that checklist: dependency, source loading, chunking, embeddings, Pinecone contract and idempotent indexing, ranked/cutoff retrieval, safe failures, CLI count reporting, then full offline verification and unchanged-input review. Each criterion test precedes its implementation; external services remain mocked in all automated tests.

## 8. Manual verification commands

With a pre-provisioned Pinecone index configured in the ignored `.env`, rebuild using `uv run python -m copilot.cli rebuild-index`. Verify the printed page/chunk totals and repeat the command to confirm stable counts. For a real retrieval check, run:

```powershell
uv run python -c "from copilot.config import get_embeddings, get_phase2_settings, get_vector_client; from copilot.knowledge import HelpSearch; s=get_phase2_settings(); h=HelpSearch(get_vector_client(), get_embeddings(), collection=str(s['pinecone_index']), min_score=float(s['min_score'])); print(h.search('How much is the delivery fee?'))"
```

Expected: the query returns at most three best-first results at or above `MIN_SCORE`, with `text`, `source`, `file`, and `score`; an irrelevant query returns `found: false`, no results, and no error when the service is available. These commands are for manual use only; no live ingestion or query is run as part of offline verification.

## 9. Risks and controls

- **Qdrant/Pinecone contract mismatch:** Preserve public helper names/result shapes but map `collection` to the Pinecone index and use the configured namespace. Documented source documents remain unchanged.
- **Index provisioning information absent:** Require a pre-provisioned 1536-dimensional cosine index; do not invent cloud, region, or index-creation settings.
- **Repeat rebuild affects other data:** Delete only vectors in the configured help namespace, never a whole shared index.
- **Embedding/index mismatch:** Validate dimensions and metric before treating indexing/search as successful.
- **False answer on irrelevant query:** Apply the score cutoff before returning results; low matches are `found: false` with no weak passage.
- **Retrieval outage:** Return a safe clear error result and preserve caller control flow.
- **Prompt-injection content in reviews:** Treat text as page data; do not call a chat model while loading/indexing. G13 remains required in the later guardrail/customer-agent integration.
- **Secrets and test network:** Use fakes/mocks and blocked sockets. Never print Pinecone/OpenAI credentials or raw provider exception payloads.
- **E1 score:** Offline fake results verify contracts only. Evaluate the real corpus only with an approved, provisioned index and report actual results.
