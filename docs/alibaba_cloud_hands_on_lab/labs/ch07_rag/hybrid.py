"""Step 6 - a tiny BM25 for Korean and Reciprocal Rank Fusion (RRF). No dependencies beyond the standard library."""
from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Callable

from langchain_core.documents import Document

WORD = re.compile(r"[0-9A-Za-z가-힣]+")


def tokenize(text: str) -> list[str]:
    """Character bigrams inside each word. Korean attaches particles to nouns ("연차휴가를" vs "연차휴가는"),
    so whole-word matching misses; bigrams still share "연차", "차휴", "휴가". Limit: no morphology,
    so common bigrams ("하는", "있는") are noisy - IDF damps them but a real analyzer (Kiwi, Mecab) does better."""
    tokens: list[str] = []
    for word in WORD.findall(text.lower()):
        tokens += [word[i : i + 2] for i in range(len(word) - 1)] if len(word) > 1 else [word]
    return tokens


class BM25:
    def __init__(self, docs: list[Document], k1: float = 1.5, b: float = 0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.tf = [Counter(tokenize(d.page_content)) for d in docs]
        self.length = [sum(tf.values()) for tf in self.tf]
        self.avg_len = (sum(self.length) / len(docs) if docs else 0) or 1.0  # empty or tokenless corpus: avoid 0-division, search() then finds nothing
        df = Counter(t for tf in self.tf for t in tf)
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query_tokens: list[str], i: int) -> float:
        tf, norm = self.tf[i], 1 - self.b + self.b * self.length[i] / self.avg_len
        return sum(self.idf[t] * tf[t] * (self.k1 + 1) / (tf[t] + self.k1 * norm) for t in set(query_tokens) if t in tf)

    def search(self, query: str, k: int = 4, doc_filter: Callable[[Document], bool] | None = None) -> list[Document]:
        q = tokenize(query)
        scored = [(self.score(q, i), d) for i, d in enumerate(self.docs) if doc_filter is None or doc_filter(d)]
        return [d for s, d in sorted(scored, key=lambda x: -x[0])[:k] if s > 0]


def rrf(rankings: list[list[Document]], k: int = 60, top: int = 4) -> list[Document]:
    """score(d) = sum over rankings of 1 / (k + rank). Only ranks matter, so BM25 and cosine scores need no calibration."""
    fused: dict[str, float] = {}
    by_id: dict[str, Document] = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, 1):
            cid = doc.metadata["chunk_id"]
            by_id[cid] = doc
            fused[cid] = fused.get(cid, 0.0) + 1.0 / (k + rank)
    return [by_id[cid] for cid in sorted(fused, key=fused.get, reverse=True)[:top]]


def hybrid_search(store, bm25: BM25, query: str, k: int = 4, fetch_k: int = 20) -> list[Document]:
    return rrf([store.similarity_search(query, k=fetch_k), bm25.search(query, k=fetch_k)], top=k)
