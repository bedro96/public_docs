"""Step 2 - loading and cleaning. Markdown/TXT/PDF -> LangChain Documents with metadata (source, page, doc_type, ...)."""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from langchain_core.documents import Document
from pypdf import PdfReader

ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\u2060\ufeff"))
PAGE_NO = re.compile(r"^\W*\d+\s*/\s*\d+\W*$", re.M)  # "- 1 / 2 -"


def clean_text(text: str) -> str:
    text = unicodedata.normalize("NFC", text)  # macOS/PDF text can arrive as decomposed Jamo
    text = text.translate(ZERO_WIDTH).replace("\u00a0", " ").replace("\r\n", "\n")
    text = re.sub(r"^[=\-_*]{5,}$", "", text, flags=re.M)  # ruler lines
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def split_front_matter(raw: str) -> tuple[dict[str, str], str]:
    m = re.match(r"---\n(.*?)\n---\n", raw, re.S)
    if not m:
        return {}, raw
    meta = dict(line.split(": ", 1) for line in m.group(1).splitlines() if ": " in line)
    return meta, raw[m.end():]


def drop_repeated_lines(pages: list[str]) -> list[str]:
    """Remove running headers/footers: lines that appear on every page, plus page-number lines."""
    if len(pages) < 2:
        return pages
    sets = [set(p.splitlines()) for p in pages]
    repeated = set.intersection(*sets)
    return [PAGE_NO.sub("", "\n".join(ln for ln in p.splitlines() if ln not in repeated)) for p in pages]


def load_pdf(path: Path, meta: dict) -> list[Document]:
    raw_pages = [page.extract_text() or "" for page in PdfReader(path).pages]
    docs = []
    for no, text in enumerate(drop_repeated_lines(raw_pages), 1):
        docs.append(Document(page_content=clean_text(text), metadata={**meta, "source": path.name, "page": no}))
    return docs


def load_documents(directory: Path, suffixes: tuple[str, ...] = (".md", ".txt", ".pdf")) -> list[Document]:
    """Front matter carries metadata for .md files; other formats get it from manifest.json (sidecar)."""
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    docs: list[Document] = []
    for path in sorted(directory.iterdir()):
        if path.suffix not in suffixes:
            continue
        if path.suffix == ".pdf":
            docs += load_pdf(path, manifest.get(path.name, {}))
            continue
        meta, body = split_front_matter(path.read_text(encoding="utf-8"))
        meta = meta or manifest.get(path.name, {})
        docs.append(Document(page_content=clean_text(body), metadata={**meta, "source": path.name}))
    return docs
