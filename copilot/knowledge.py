"""Loading, indexing, and searching the supplied customer help pages."""

from __future__ import annotations

import hashlib
import os
import re
from pathlib import Path
from typing import Any

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pinecone.exceptions import NotFoundException


_DOCUMENT_EMBEDDING_CONTEXT = "Frequently asked customer support question: "
_DOCUMENT_ANSWER_CONTEXT = ". Answer from QuickBasket: "
_QUERY_EMBEDDING_CONTEXT = "Customer asks about QuickBasket: "
_QUERY_STOP_WORDS = frozenset({
    "about", "after", "also", "and", "are", "can", "could", "did", "does",
    "for", "from", "have", "how", "into", "is", "it", "may", "must", "not",
    "of", "on", "our", "should", "the", "their", "them", "there", "these",
    "this", "those", "to", "was", "were", "what", "when", "where", "which",
    "who", "with", "would", "you", "your", "quickbasket",
})


def _namespace() -> str:
    """Return the configured help namespace without exposing secrets."""
    namespace = os.getenv("PINECONE_NAMESPACE", "").strip()
    if not namespace:
        raise RuntimeError("PINECONE_NAMESPACE is missing. Set it in .env.")
    return namespace


def _index(client: Any, collection: str) -> Any:
    """Return the configured Pinecone index handle."""
    if not collection.strip():
        raise RuntimeError("PINECONE_INDEX is missing. Set it in .env.")
    return client.Index(collection)


def _response_value(response: Any, name: str, default: Any = None) -> Any:
    """Read one field from the SDK's object or dictionary response forms."""
    if isinstance(response, dict):
        return response.get(name, default)
    return getattr(response, name, default)


def _term_root(term: str) -> str:
    """Apply a deliberately small suffix normalizer for lexical support checks."""
    if len(term) > 5 and term.endswith("ies"):
        return term[:-3] + "y"
    if len(term) > 5 and term.endswith("ing"):
        return term[:-3]
    if len(term) > 4 and term.endswith("ed"):
        return term[:-2]
    if len(term) > 4 and term.endswith("es"):
        return term[:-2]
    if len(term) > 3 and term.endswith("s"):
        return term[:-1]
    return term


def _has_query_term_support(query: str, text: str) -> bool:
    """Require content-word overlap so cosine alone cannot cite an unrelated page."""
    query_terms = {
        _term_root(term)
        for term in re.findall(r"[a-z0-9]+", query.casefold())
        if len(term) >= 3 and term not in _QUERY_STOP_WORDS
    }
    text_terms = {
        _term_root(term)
        for term in re.findall(r"[a-z0-9]+", text.casefold())
        if len(term) >= 3
    }
    return any(
        left == right
        or (min(len(left), len(right)) >= 5 and (left.startswith(right) or right.startswith(left)))
        for left in query_terms
        for right in text_terms
    )


def _validate_index(client: Any, index: Any, collection: str) -> None:
    """Require the existing Pinecone index to match embeddings and metric."""
    try:
        description = client.describe_index(collection)
    except Exception as exc:
        raise RuntimeError("Configured Pinecone index is missing or unavailable.") from exc
    dimension = _response_value(description, "dimension")
    metric = _response_value(description, "metric")
    if dimension != 1536:
        raise RuntimeError("Configured Pinecone index must use dimension 1536.")
    if str(metric).casefold() != "cosine":
        raise RuntimeError("Configured Pinecone index must use cosine similarity.")


def load_help_pages(folder: str = "data/help") -> list[Document]:
    """Load one source-preserving Document for each Markdown help page.

    Only the supplied Markdown folder is read. A missing or empty folder yields
    an empty corpus, which callers can safely treat as no available help pages.
    """
    help_folder = Path(folder)
    if not help_folder.is_dir():
        return []

    pages: list[Document] = []
    for path in sorted(help_folder.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        title = next(
            (line[2:].strip() for line in content.splitlines() if line.startswith("# ")),
            path.stem,
        )
        pages.append(Document(page_content=content, metadata={"file": path.name, "title": title}))
    return pages


def split_pages(pages: list[Document], max_chars: int = 800) -> list[Document]:
    """Split help pages at Markdown section headings and then by character size."""
    if max_chars < 1:
        raise ValueError("max_chars must be a positive integer")

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=max_chars,
        chunk_overlap=min(80, max_chars // 10),
        length_function=len,
        separators=["\n\n", "\n", " ", ""],
        keep_separator=True,
    )
    chunks: list[Document] = []
    for page in pages:
        title = str(page.metadata.get("title", ""))
        file_name = str(page.metadata.get("file", ""))
        section_heading = title
        section_lines: list[str] = []

        def append_section() -> None:
            section_text = "\n".join(section_lines).strip()
            if not section_text:
                return
            for content in splitter.split_text(section_text):
                if not content.strip():
                    continue
                metadata = {
                    **page.metadata,
                    "file": file_name,
                    "title": title,
                    "heading": section_heading,
                    "source": f"{title} › {section_heading}",
                }
                chunks.append(Document(page_content=content, metadata=metadata))

        for line in page.page_content.splitlines():
            heading_match = re.match(r"^##\s+(.+?)\s*$", line)
            if heading_match:
                append_section()
                section_heading = heading_match.group(1).strip()
                section_lines = [line]
            else:
                section_lines.append(line)
        append_section()
    return chunks


def _stable_id(chunk: Document) -> str:
    """Build an ID from the chunk's source and exact content."""
    identity = "\0".join(
        (
            str(chunk.metadata.get("file", "")),
            str(chunk.metadata.get("heading", "")),
            chunk.page_content,
        )
    )
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()


def build_index(
    client: Any,
    embeddings: Any,
    collection: str = "quickbasket_help",
    folder: str = "data/help",
) -> dict[str, int]:
    """Replace the configured Pinecone help namespace with the current corpus."""
    namespace = _namespace()
    index = _index(client, collection)
    _validate_index(client, index, collection)
    pages = load_help_pages(folder)
    chunks = split_pages(pages)
    records: list[dict[str, Any]] = []
    if chunks:
        embedding_texts = [
            f"{_DOCUMENT_EMBEDDING_CONTEXT}{chunk.metadata.get('heading', '')}"
            f"{_DOCUMENT_ANSWER_CONTEXT}{chunk.page_content}"
            for chunk in chunks
        ]
        vectors = embeddings.embed_documents(embedding_texts)
        if len(vectors) != len(chunks) or any(len(vector) != 1536 for vector in vectors):
            raise RuntimeError("Configured embeddings must return 1536 dimensions for every chunk.")
        records = [
            {
                "id": _stable_id(chunk),
                "values": vector,
                "metadata": {
                    **chunk.metadata,
                    "text": chunk.page_content,
                },
            }
            for chunk, vector in zip(chunks, vectors, strict=True)
        ]
    try:
        index.delete(delete_all=True, namespace=namespace)
    except NotFoundException as exc:
        # Pinecone returns 404 when delete_all targets a namespace with no vectors.
        # That is the expected initial-ingestion state; other 404s still fail closed.
        if "namespace not found" not in str(exc).casefold():
            raise
    if records:
        index.upsert(vectors=records, namespace=namespace)
    return {"pages": len(pages), "chunks": len(chunks)}


class HelpSearch:
    """Search the configured Pinecone help namespace with safe result shaping."""

    def __init__(
        self,
        client: Any,
        embeddings: Any,
        collection: str = "quickbasket_help",
        min_score: float = 0.6,
    ) -> None:
        self.client = client
        self.embeddings = embeddings
        self.collection = collection
        self.min_score = min_score
        self.allowed_files = {path.name for path in Path("data/help").glob("*.md")}

    def search(self, query: str) -> dict[str, Any]:
        """Return up to three relevant help chunks or a safe not-found/error."""
        try:
            namespace = _namespace()
            index = _index(self.client, self.collection)
            _validate_index(self.client, index, self.collection)
            vector = self.embeddings.embed_query(f"{_QUERY_EMBEDDING_CONTEXT}{query}")
            if len(vector) != 1536:
                raise RuntimeError("Configured embeddings must return 1536 dimensions for queries.")
            response = index.query(
                vector=vector,
                top_k=20,
                namespace=namespace,
                include_metadata=True,
            )
            matches = _response_value(response, "matches", []) or []
            eligible: list[dict[str, Any]] = []
            for match in matches:
                score = _response_value(match, "score")
                metadata = _response_value(match, "metadata", {}) or {}
                if score is None or float(score) < self.min_score:
                    continue
                file_name = str(metadata.get("file", ""))
                if file_name not in self.allowed_files:
                    continue
                text = str(metadata.get("text", ""))
                support_text = (
                    f"{metadata.get('title', '')} {metadata.get('heading', '')} {text}"
                )
                if not _has_query_term_support(query, support_text):
                    continue
                eligible.append(
                    {
                        "text": text,
                        "source": str(metadata.get("source", "")),
                        "file": file_name,
                        "score": float(score),
                    }
                )
            eligible.sort(key=lambda item: item["score"], reverse=True)
            results = eligible[:3]
            return {"found": bool(results), "results": results, "error": None}
        except Exception:
            return {
                "found": False,
                "results": [],
                "error": "The help center search is temporarily unavailable.",
            }
