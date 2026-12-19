"""Step 3 - chunking Korean text: sentence-aware recursive splitting and heading-aware Markdown splitting."""
from __future__ import annotations

import re
import statistics

from langchain_core.documents import Document
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

# Paragraph -> line -> sentence end (.!? followed by space) -> space -> character.
SEPARATORS = [r"\n\n", r"\n", r"[.!?](?=\s)", r"\s", ""]
SECTION_KEY = re.compile(r"^(제\d+[조장]|Q\d+)")


def make_splitter(chunk_size: int = 400, chunk_overlap: int = 60) -> RecursiveCharacterTextSplitter:
    # is_separator_regex + keep_separator="end": cut after "다." and keep the period in the previous chunk.
    return RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap, separators=SEPARATORS,
        is_separator_regex=True, keep_separator="end", length_function=len,
    )


def section_key(section: str) -> str:
    m = SECTION_KEY.match(section)
    return m.group(1) if m else section


def split_markdown(doc: Document, chunk_size: int, chunk_overlap: int) -> list[Document]:
    """One chunk per `##` section (sections longer than chunk_size are split further).
    The title and section heading are prepended so every chunk is understandable on its own."""
    sections = MarkdownHeaderTextSplitter([("#", "h1"), ("##", "section")]).split_text(doc.page_content)
    out: list[Document] = []
    for sec in make_splitter(chunk_size, chunk_overlap).split_documents(sections):
        heading = sec.metadata.get("section", "")
        meta = {**doc.metadata, "section": heading, "section_key": section_key(heading)}
        title = doc.metadata.get("title", doc.metadata["source"])
        out.append(Document(page_content=f"{title} > {heading}\n{sec.page_content}" if heading else sec.page_content, metadata=meta))
    return out


def split_documents(docs: list[Document], chunk_size: int = 400, chunk_overlap: int = 60, heading_aware: bool = True) -> list[Document]:
    chunks: list[Document] = []
    for doc in docs:
        if heading_aware and doc.metadata["source"].endswith(".md"):
            pieces = split_markdown(doc, chunk_size, chunk_overlap)
        else:
            pieces = make_splitter(chunk_size, chunk_overlap).split_documents([doc])
            label = f"p.{doc.metadata['page']}" if "page" in doc.metadata else ""
            for p in pieces:
                p.metadata.update(section=label, section_key=label)
        chunks += pieces
    counters: dict[str, int] = {}
    for c in chunks:
        n = counters[c.metadata["source"]] = counters.get(c.metadata["source"], 0) + 1
        c.metadata["chunk_id"] = f"{c.metadata['source']}#{n}"
    spots: dict[tuple, list[Document]] = {}  # chunks of one section (or one page) would get the same citation label
    for c in chunks:
        spots.setdefault((c.metadata["source"], c.metadata.get("section_key", "")), []).append(c)
    for same in spots.values():
        for part, c in enumerate(same if len(same) > 1 else [], 1):
            c.metadata["part"] = part
    return chunks


def chunk_stats(chunks: list[Document]) -> dict[str, float]:
    sizes = [len(c.page_content) for c in chunks]
    ends = sum(1 for c in chunks if c.page_content.rstrip()[-1:] in ".!?다요")
    return {"chunks": len(sizes), "mean": round(statistics.mean(sizes)), "min": min(sizes), "max": max(sizes),
            "ends_cleanly": round(ends / len(sizes), 2)}
