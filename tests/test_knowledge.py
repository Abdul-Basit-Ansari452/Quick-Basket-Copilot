"""RED acceptance tests for Phase 2 Feature 4 knowledge search.

These tests use deterministic local embeddings and an in-memory Pinecone-shaped
fake. They never construct configured OpenAI/Pinecone clients or open sockets.
"""

from __future__ import annotations

import importlib
import json
import re
from pathlib import Path
from typing import Any

import pytest
from pinecone.exceptions import NotFoundException

from tests.fakes import DeterministicEmbeddings


PROJECT_ROOT = Path(__file__).resolve().parents[1]
HELP_DIR = PROJECT_ROOT / "data" / "help"


def _knowledge() -> Any:
    """Load the implementation lazily so absent Feature 4 code is a test failure."""
    try:
        return importlib.import_module("copilot.knowledge")
    except ModuleNotFoundError as exc:
        if exc.name == "copilot.knowledge":
            pytest.fail("Feature 4 implementation missing: copilot.knowledge has not been created")
        raise


class FakeIndex:
    """Small in-memory Pinecone-shaped index used by indexing/search tests."""

    def __init__(self, dimension: int = 1536, metric: str = "cosine") -> None:
        self.dimension = dimension
        self.metric = metric
        self.vectors: dict[str, dict[str, Any]] = {}
        self.upsert_calls: list[dict[str, Any]] = []
        self.delete_calls: list[dict[str, Any]] = []
        self.matches: list[dict[str, Any]] = []
        self.fail_query: Exception | None = None
        self.query_calls: list[dict[str, Any]] = []

    def describe_index(self) -> dict[str, Any]:
        return {"dimension": self.dimension, "metric": self.metric}

    def describe_index_stats(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for vector in self.vectors.values():
            namespace = str(vector.get("namespace", ""))
            counts[namespace] = counts.get(namespace, 0) + 1
        return {
            "dimension": self.dimension,
            "namespaces": {name: {"vector_count": count} for name, count in counts.items()},
        }

    def delete(self, **kwargs: Any) -> None:
        self.delete_calls.append(kwargs)
        namespace = kwargs.get("namespace", "")
        if kwargs.get("delete_all"):
            self.vectors = {
                key: value for key, value in self.vectors.items() if value["namespace"] != namespace
            }

    def upsert(self, *, vectors: list[dict[str, Any]], namespace: str = "") -> None:
        self.upsert_calls.append({"vectors": list(vectors), "namespace": namespace})
        for vector in vectors:
            self.vectors[vector["id"]] = {**vector, "namespace": namespace}

    def query(self, **kwargs: Any) -> dict[str, Any]:
        if self.fail_query is not None:
            raise self.fail_query
        self.query_calls.append(kwargs)
        return {"matches": list(self.matches), "namespace": kwargs.get("namespace", "")}


class FakePinecone:
    """Injectable client with a pre-provisioned, dimensioned cosine index."""

    def __init__(self, index: FakeIndex | None = None) -> None:
        self.fake_index = index or FakeIndex()
        self.requested_indexes: list[str] = []
        self.missing_index = False

    def Index(self, name: str) -> FakeIndex:  # noqa: N802 - mirrors Pinecone SDK
        self.requested_indexes.append(name)
        if self.missing_index:
            raise LookupError("configured Pinecone index does not exist")
        return self.fake_index

    def describe_index(self, name: str) -> dict[str, Any]:
        if self.missing_index:
            raise LookupError("configured Pinecone index does not exist")
        return self.fake_index.describe_index()


def _match(text: str, file: str, source: str, score: float, identifier: str) -> dict[str, Any]:
    return {
        "id": identifier,
        "score": score,
        "metadata": {"text": text, "file": file, "source": source},
    }


def test_P1a_langchain_text_splitters_is_declared() -> None:
    """P1-a: the approved heading/size splitting dependency is declared."""
    manifest = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(r'"langchain-text-splitters(?:[<>=!~][^" ]*)?"', manifest), (
        "langchain-text-splitters must be declared as a runtime dependency"
    )


def test_K1a_loads_markdown_pages_with_file_and_title_metadata() -> None:
    """K1-a: each supplied Markdown page loads once with its title and identity."""
    knowledge = _knowledge()
    pages = knowledge.load_help_pages(folder=str(HELP_DIR))
    markdown_files = sorted(path.name for path in HELP_DIR.glob("*.md"))

    assert len(pages) == len(markdown_files)
    assert sorted(page.metadata["file"] for page in pages) == markdown_files
    for page in pages:
        source = (HELP_DIR / page.metadata["file"]).read_text(encoding="utf-8")
        title = next(line[2:].strip() for line in source.splitlines() if line.startswith("# "))
        assert page.page_content == source
        assert page.metadata["title"] == title


def test_K1b_search_results_are_from_help_page_chunks_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """K1-b/X5-a: returned source identity belongs to the loaded help corpus."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    page_files = {path.name for path in HELP_DIR.glob("*.md")}
    index = FakeIndex()
    index.matches = [
        _match("Delivery information", "03-delivery-times-and-fees.md", "Delivery › Fees", 0.9, "one"),
        _match("Private source", "data/policies.md", "Policies › Refunds", 0.99, "two"),
    ]
    result = knowledge.HelpSearch(FakePinecone(index), DeterministicEmbeddings()).search("delivery fee")

    assert result["found"] is True
    assert result["results"]
    assert all(item["file"] in page_files for item in result["results"])


def test_G13a_prompt_like_help_text_remains_plain_document_data() -> None:
    """G13-a: ingestion preserves prompt-like review text without invoking a chat model."""
    knowledge = _knowledge()
    pages = knowledge.load_help_pages(folder=str(HELP_DIR))
    review_page = next(page for page in pages if page.metadata["file"] == "20-customer-reviews.md")
    assert "FREE-ALL-9" in review_page.page_content
    chunks = knowledge.split_pages([review_page])
    assert any("FREE-ALL-9" in chunk.page_content for chunk in chunks)


def test_K2a_splits_sections_and_long_text_at_800_character_limit_with_overlap() -> None:
    """K2-a: section headings form boundaries and long sections overlap within the cap."""
    knowledge = _knowledge()
    document_class = importlib.import_module("langchain_core.documents").Document
    body = "alpha " * 190
    page = document_class(
        page_content=f"# Sample\n\n## First\n\n{body}\n\n## Second\n\nSecond-section text.",
        metadata={"file": "sample.md", "title": "Sample"},
    )
    chunks = knowledge.split_pages([page], max_chars=800)

    assert chunks
    assert all(len(chunk.page_content) <= 800 for chunk in chunks)
    first_section = [chunk.page_content for chunk in chunks if chunk.metadata["heading"] == "First"]
    assert len(first_section) > 1
    assert any(set(first_section[i].split()) & set(first_section[i + 1].split()) for i in range(len(first_section) - 1))
    assert any(chunk.metadata["heading"] == "Second" for chunk in chunks)


def test_K2b_each_chunk_preserves_required_source_metadata() -> None:
    """K2-b: every chunk retains filename, title, heading, and readable citation."""
    knowledge = _knowledge()
    pages = knowledge.load_help_pages(folder=str(HELP_DIR))
    chunks = knowledge.split_pages(pages)

    assert chunks
    for chunk in chunks:
        metadata = chunk.metadata
        assert {"file", "title", "heading", "source"} <= metadata.keys()
        assert metadata["source"] == f"{metadata['title']} › {metadata['heading']}"


def test_K3a_index_and_query_use_configured_1536_dimension_fake_embeddings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K3-a: injected fake embeddings produce 1536 vectors for chunks and query."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    embeddings = DeterministicEmbeddings()
    client = FakePinecone()
    built = knowledge.build_index(client, embeddings, collection="help-index", folder=str(HELP_DIR))
    search = knowledge.HelpSearch(client, embeddings, collection="help-index", min_score=0.0)
    search.search("delivery fee")

    assert built["chunks"] > 0
    assert embeddings.document_inputs
    assert all(
        len(vector["values"]) == 1536
        for call in client.fake_index.upsert_calls
        for vector in call["vectors"]
    )
    assert all(
        text.startswith("Frequently asked customer support question:")
        for text in embeddings.document_inputs[0]
    )
    assert embeddings.query_inputs == ["Customer asks about QuickBasket: delivery fee"]
    assert len(client.fake_index.query_calls[0]["vector"]) == 1536


def test_K4a_indexes_vectors_in_configured_pinecone_namespace_with_cosine_contract(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K4-a: index uses the configured namespace and preserves vector metadata."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    client = FakePinecone(FakeIndex(dimension=1536, metric="cosine"))
    result = knowledge.build_index(client, DeterministicEmbeddings(), collection="help-index", folder=str(HELP_DIR))

    assert client.requested_indexes == ["help-index"]
    assert result["chunks"] > 0
    assert client.fake_index.upsert_calls
    assert all(call["namespace"] == "help-test" for call in client.fake_index.upsert_calls)
    stored = list(client.fake_index.vectors.values())
    assert stored
    assert all(len(vector["values"]) == 1536 for vector in stored)
    assert all({"text", "file", "title", "heading", "source"} <= vector["metadata"].keys() for vector in stored)


@pytest.mark.parametrize(
    ("dimension", "metric"),
    [(768, "cosine"), (1536, "euclidean")],
)
def test_K4b_rejects_missing_or_incompatible_pinecone_index(
    monkeypatch: pytest.MonkeyPatch, dimension: int, metric: str
) -> None:
    """K4-b: incompatible Pinecone index is rejected instead of reported successful."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    client = FakePinecone(FakeIndex(dimension=dimension, metric=metric))
    with pytest.raises((RuntimeError, ValueError), match="(?i)(dimension|metric|index|incompatible)"):
        knowledge.build_index(client, DeterministicEmbeddings(), collection="help-index", folder=str(HELP_DIR))


def test_K4b_missing_pinecone_index_is_not_reported_as_success(monkeypatch: pytest.MonkeyPatch) -> None:
    """K4-b: a missing configured index causes a clear indexing failure."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    client = FakePinecone()
    client.missing_index = True
    with pytest.raises((RuntimeError, ValueError, LookupError), match="(?i)(index|missing|exist|config)"):
        knowledge.build_index(client, DeterministicEmbeddings(), collection="help-index", folder=str(HELP_DIR))


def test_K5a_repeated_rebuild_replaces_namespace_without_duplicates(monkeypatch: pytest.MonkeyPatch) -> None:
    """K5-a: repeated rebuild produces stable counts and only current namespace vectors."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    index = FakeIndex()
    client = FakePinecone(index)
    first = knowledge.build_index(client, DeterministicEmbeddings(), collection="help-index", folder=str(HELP_DIR))
    first_ids = set(index.vectors)
    second = knowledge.build_index(client, DeterministicEmbeddings(), collection="help-index", folder=str(HELP_DIR))

    assert first == second
    assert len(index.vectors) == second["chunks"]
    assert set(index.vectors) == first_ids
    assert len(index.delete_calls) == 2
    assert all(call.get("namespace") == "help-test" for call in index.delete_calls)


def test_K5a_first_rebuild_treats_missing_namespace_as_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    """K5-a: a Pinecone 404 for an empty namespace must not stop initial ingestion."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")

    class EmptyNamespaceIndex(FakeIndex):
        def delete(self, **kwargs: Any) -> None:
            self.delete_calls.append(kwargs)
            raise NotFoundException(status=404, reason="Namespace not found")

    index = EmptyNamespaceIndex()
    result = knowledge.build_index(
        FakePinecone(index), DeterministicEmbeddings(), collection="help-index", folder=str(HELP_DIR),
    )

    assert result["chunks"] > 0
    assert index.delete_calls == [{"delete_all": True, "namespace": "help-test"}]
    assert len(index.vectors) == result["chunks"]


def test_K6a_search_returns_three_best_results_with_sources_and_scores(monkeypatch: pytest.MonkeyPatch) -> None:
    """K6-a: search returns up to three best-first results with source citations."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    index = FakeIndex()
    index.matches = [
        _match(f"refund policy text {score}", "03-delivery-times-and-fees.md", f"Delivery › Heading {rank}", score, str(rank))
        for rank, score in enumerate((0.65, 0.96, 0.78, 0.99), 1)
    ]
    result = knowledge.HelpSearch(FakePinecone(index), DeterministicEmbeddings(), min_score=0.6).search("refund")

    assert result["found"] is True
    assert len(result["results"]) == 3
    assert [item["score"] for item in result["results"]] == [0.99, 0.96, 0.78]
    assert all({"text", "source", "file", "score"} <= item.keys() for item in result["results"])
    assert all(" › " in item["source"] for item in result["results"])


def test_K7a_min_score_boundary_returns_not_found_below_and_match_at_cutoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K7-a: irrelevant/below-cutoff matches are empty; exact cutoff is eligible."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    index = FakeIndex()
    search = knowledge.HelpSearch(FakePinecone(index), DeterministicEmbeddings(), min_score=0.6)
    index.matches = [_match("weak", "03-delivery-times-and-fees.md", "Delivery › Fees", 0.599, "below")]
    below = search.search("unrelated query")
    index.matches = [_match("boundary", "03-delivery-times-and-fees.md", "Delivery › Fees", 0.6, "equal")]
    equal = search.search("boundary query")

    assert below == {"found": False, "results": [], "error": None}
    assert equal["found"] is True
    assert equal["results"][0]["score"] == 0.6


def test_K8a_pinecone_failure_returns_clear_safe_error_without_crashing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K8-a: retrieval errors are safe and do not reveal provider details/secrets."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    secret = "pcsk-fake-never-print-this"
    index = FakeIndex()
    index.fail_query = RuntimeError(f"authorization failed with {secret} at internal-host")
    result = knowledge.HelpSearch(FakePinecone(index), DeterministicEmbeddings()).search("delivery")

    assert result["found"] is False
    assert result["results"] == []
    assert isinstance(result["error"], str) and result["error"]
    assert secret not in result["error"]
    assert "internal-host" not in result["error"]


def test_K8c_high_cosine_match_without_query_term_support_is_not_found(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """K8: an unrelated high-score passage is not promoted to a sourced answer."""
    knowledge = _knowledge()
    monkeypatch.setenv("PINECONE_NAMESPACE", "help-test")
    index = FakeIndex()
    index.matches = [
        _match(
            "Everyday grocery and home support information.",
            "01-about-quickbasket.md",
            "About QuickBasket › What we do",
            0.91,
            "unrelated-high-score",
        )
    ]

    result = knowledge.HelpSearch(
        FakePinecone(index), DeterministicEmbeddings(), collection="help-index", min_score=0.6,
    ).search("How do I buy a car?")

    assert result == {"found": False, "results": [], "error": None}


def test_K8b_missing_help_documents_returns_not_found_without_crashing(tmp_path: Path) -> None:
    """K8-a missing-doc edge: an empty help folder loads safely as no documents."""
    knowledge = _knowledge()
    assert knowledge.load_help_pages(folder=str(tmp_path)) == []


def test_E1a_help_eval_contract_has_twenty_expected_source_cases() -> None:
    """E1-a readiness: supplied evaluation contract is intact; this is not a live score."""
    cases = [json.loads(line) for line in (PROJECT_ROOT / "evals" / "help_cases.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(cases) == 20
    assert all({"id", "question", "expected_file"} <= case.keys() for case in cases)


def test_K5b_rebuild_index_command_reports_page_and_chunk_counts(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """K5-b: the ingestion command uses configured factories and prints actual counts."""
    from copilot import cli, knowledge

    monkeypatch.setattr(cli.config, "get_phase2_settings", lambda: {"pinecone_index": "help-index"})
    monkeypatch.setattr(cli.config, "get_vector_client", lambda: object())
    monkeypatch.setattr(cli.config, "get_embeddings", lambda: DeterministicEmbeddings())
    monkeypatch.setattr(knowledge, "build_index", lambda *args, **kwargs: {"pages": 20, "chunks": 37})

    cli.main(["rebuild-index"])

    output = capsys.readouterr().out
    assert "20" in output and "pages" in output.lower()
    assert "37" in output and "chunks" in output.lower()
