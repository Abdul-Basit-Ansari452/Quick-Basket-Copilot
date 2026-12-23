"""Loading, indexing, and searching the supplied customer help pages."""

from __future__ import annotations

from pathlib import Path

from langchain_core.documents import Document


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
