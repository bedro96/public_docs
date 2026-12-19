"""Rerank client for Qwen (qwen3-rerank) over the OpenAI-compatible `/compatible-api/v1/reranks` path.

LangChain's community `DashScopeRerank` always sends `gte-rerank` whatever you pass, so we call the endpoint directly.
Scores are 0-1 and only comparable inside one request. Limits (docs, 2026-12-19): 500 documents, 4,000 tokens per
document, 120,000 tokens per request; over-limit requests fail with HTTP 400 instead of truncating.
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import httpx
from langchain_core.callbacks import Callbacks
from langchain_core.documents import BaseDocumentCompressor, Document
from pydantic import ConfigDict, Field


class QwenReranker(BaseDocumentCompressor):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    api_key: str
    base_url: str  # .../compatible-api/v1
    model: str = "qwen3-rerank"
    top_n: int | None = 3
    instruct: str | None = None
    timeout: float = 30.0
    http_client: httpx.Client | None = Field(default=None, exclude=True)  # tests inject a MockTransport client

    def rerank(self, query: str, documents: Sequence[str]) -> list[tuple[int, float]]:
        """Return (index into `documents`, relevance_score) pairs, best first."""
        body: dict[str, Any] = {"model": self.model, "query": query, "documents": list(documents)}
        if self.top_n is not None:
            body["top_n"] = self.top_n
        if self.instruct:
            body["instruct"] = self.instruct
        client = self.http_client or httpx.Client(timeout=self.timeout)
        resp = client.post(
            f"{self.base_url.rstrip('/')}/reranks", json=body, headers={"Authorization": f"Bearer {self.api_key}"}
        )
        resp.raise_for_status()
        return [(r["index"], r["relevance_score"]) for r in resp.json()["results"]]

    def compress_documents(
        self, documents: Sequence[Document], query: str, callbacks: Callbacks = None
    ) -> Sequence[Document]:
        if not documents:
            return []
        ranked = self.rerank(query, [d.page_content for d in documents])
        return [
            Document(page_content=documents[i].page_content, metadata={**documents[i].metadata, "relevance_score": s})
            for i, s in ranked
        ]
