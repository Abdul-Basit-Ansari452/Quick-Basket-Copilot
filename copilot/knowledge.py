"""Loading, indexing, and searching the supplied customer help pages."""

from __future__ import annotations

import re
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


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
