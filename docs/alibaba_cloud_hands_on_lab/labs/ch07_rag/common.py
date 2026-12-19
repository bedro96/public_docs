"""Helpers shared by the chapter 7 scripts.

Scripts are run as `python labs/ch07_rag/NN_name.py`, so each one starts with
    sys.path.insert(0, str(Path(__file__).parent))
and then `from common import ...` (plus loaders / chunking / hybrid / generation). Nothing here needs a key
unless `get_backends(mock=False)` is called.
"""
from __future__ import annotations

import json
import math
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore

from qwenlab.config import MissingApiKeyError, load_settings
from qwenlab.fakes import FakeDashScope
from qwenlab.models import get_embeddings, get_reranker
from qwenlab.rerank import QwenReranker

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "ch07"
# Measured with tiktoken cl100k on Korean prose (research/R3_pitfalls.md section 22). Qwen's tokenizer differs: an estimate.
TOKENS_PER_KOREAN_CHAR = 0.87


def estimate_tokens(chars: int) -> int:
    return math.ceil(chars * TOKENS_PER_KOREAN_CHAR)


def run_main(main: Callable[[], None]) -> None:
    """Friendly exit instead of a traceback when DASHSCOPE_API_KEY is missing."""
    try:
        main()
    except MissingApiKeyError as exc:
        print(f"[키 없음 / no key] {exc}")
        print("키 없이 구조만 보려면 `--mock` 을 붙여 실행하세요. / Add `--mock` to run against the fake server.")


def wants_mock() -> bool:
    return "--mock" in sys.argv[1:]


@dataclass
class Backends:
    embeddings: Embeddings
    reranker: QwenReranker
    fake: FakeDashScope | None = None  # only in mock mode: lets a script inspect the HTTP requests


def get_backends(mock: bool, top_n: int = 4) -> Backends:
    """mock=True runs the real OpenAIEmbeddings / QwenReranker against FakeDashScope (no key, no network)."""
    if not mock:
        return Backends(get_embeddings(), get_reranker(top_n=top_n))
    fake = FakeDashScope()
    client, async_client = fake.clients()
    settings = load_settings({"DASHSCOPE_API_KEY": "test-key"})
    return Backends(get_embeddings(settings, http_client=client, http_async_client=async_client),
                    get_reranker(settings, top_n=top_n, http_client=client), fake)


def chat_kwargs(mock: bool, responder: Callable[[dict], dict] | None = None) -> tuple[dict, FakeDashScope | None]:
    """Keyword arguments for get_chat_model / get_structured_model. Mock: the real ChatQwen talks to a FakeDashScope
    whose `responder(body) -> {"content": ..., "tool_calls": [...]}` plays the model. Live: no extra arguments."""
    if not mock:
        return {}, None
    fake = FakeDashScope(responder=responder) if responder else FakeDashScope()
    client, async_client = fake.clients()
    return {"settings": load_settings({"DASHSCOPE_API_KEY": "test-key"}), "http_client": client, "http_async_client": async_client}, fake


def load_eval(path: Path | None = None) -> list[dict]:
    lines = (path or DATA_DIR / "eval.jsonl").read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def load_chunks(chunk_size: int = 400, chunk_overlap: int = 60) -> list[Document]:
    from chunking import split_documents
    from loaders import load_documents

    return split_documents(load_documents(DATA_DIR), chunk_size, chunk_overlap)


def build_store(embeddings: Embeddings, chunks: list[Document] | None = None) -> InMemoryVectorStore:
    return InMemoryVectorStore.from_documents(chunks if chunks is not None else load_chunks(), embeddings)


def citation_label(meta: dict) -> str:
    """`[05_FAQ.md §Q5]` / `[08_복리후생_안내.pdf §p.2]` - the label the answer must quote. Chunks sharing a section get `-1`, `-2` (`part`)."""
    return f"[{meta['source']} §{meta.get('section_key') or meta.get('page') or '본문'}{'-%s' % meta['part'] if meta.get('part') else ''}]"


def format_context(docs: list[Document]) -> str:
    """Labelled blocks. The label is what the model copies into its citations; `updated` lets it prefer newer text."""
    return "\n\n".join(
        f"<문서 id=\"{citation_label(d.metadata)}\" 유형=\"{d.metadata.get('doc_type', '?')}\" 갱신=\"{d.metadata.get('updated', '?')}\">\n"
        f"{d.page_content}\n</문서>" for d in docs
    )


def hit_rank(docs: list[Document], item: dict) -> int | None:
    """1-based rank of the first chunk that holds the key phrase, from the expected file or an `also_ok` file that answers the same question."""
    evidence = [(item["source"], item["key_phrase"]), *((a["source"], a["key_phrase"]) for a in item.get("also_ok", []))]
    for rank, d in enumerate(docs, 1):
        if any(d.metadata["source"] == src and phrase in d.page_content for src, phrase in evidence):
            return rank
    return None


def retrieval_metrics(search: Callable[[str], list[Document]], items: list[dict], ks: tuple[int, ...] = (1, 4)) -> dict[str, float]:
    """hit@k = share of questions whose evidence is in the top k; MRR = mean of 1/rank. No-answer items are skipped."""
    ranks = [hit_rank(search(i["question"]), i) for i in items if i["answerable"]]
    n = len(ranks)
    metrics = {f"hit@{k}": round(sum(1 for r in ranks if r and r <= k) / n, 2) for k in ks}
    metrics["mrr"] = round(sum(1 / r for r in ranks if r) / n, 3)
    return metrics
