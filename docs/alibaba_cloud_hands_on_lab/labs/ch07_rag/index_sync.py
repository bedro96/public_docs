"""Incremental indexing with ONE source of truth behind every retriever (vector store, BM25, result cache).

`ledger` + `docs` describe what was verifiably written. The BM25 index and the cache are rebuilt from them after every
apply, so a plan that changes a chunk's text or `access` changes what EVERY retrieval path returns.
"""
import hashlib
import json
from contextlib import suppress

from hybrid import BM25
from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_core.vectorstores import InMemoryVectorStore


class IndexMismatch(RuntimeError):
    """The store does not hold what was written, e.g. the embedder returned fewer vectors than documents."""


def content_hash(doc: Document) -> str:
    """Hash the text AND the metadata: `access: all -> manager` with identical text is still a change (a stale permission stays searchable)."""
    payload = json.dumps([doc.page_content, doc.metadata], sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def plan_reindex(indexed: dict[str, str], chunks: list[Document]) -> dict[str, list]:
    """`indexed` maps chunk_id -> hash of what is in the store. Chunk ids are stable ("source#n"), so edits become updates."""
    new = {c.metadata["chunk_id"]: c for c in chunks}
    return {"add": [c for i, c in new.items() if i not in indexed],
            "update": [c for i, c in new.items() if i in indexed and indexed[i] != content_hash(c)],
            "delete": [i for i in indexed if i not in new]}


def acl_filter(roles: set[str]):
    """One predicate for every retrieval path (vector, BM25, rerank candidates): never filter only the last step."""
    return lambda d: d.metadata.get("access", "all") in roles


class RagIndex:
    def __init__(self, embeddings: Embeddings, batch_size: int = 10):
        self.store, self.batch_size = InMemoryVectorStore(embeddings), batch_size  # 10 = DashScope's embedding batch limit
        self.ledger: dict[str, str] = {}  # chunk_id -> hash of what the store was verified to hold
        self.docs: dict[str, Document] = {}  # chunk_id -> that committed chunk
        self.bm25, self.cache = BM25([]), {}

    def sync(self, chunks: list[Document]) -> dict[str, list]:
        self.reconcile()
        plan = plan_reindex(self.ledger, chunks)
        self.apply(plan)
        return plan

    def reconcile(self) -> list[str]:
        """Forget ledger entries the store cannot back up (id missing or content differs) so the next plan redoes them."""
        stored = {d.id: content_hash(d) for d in self.store.get_by_ids(list(self.ledger))}
        stale = [i for i, h in self.ledger.items() if stored.get(i) != h]
        for cid in stale:
            del self.ledger[cid], self.docs[cid]
        if stale:
            self._refresh()
        return stale

    def apply(self, plan: dict[str, list]) -> None:
        """New versions first (same id = overwrite), stale ids last. The ledger gets an entry only for chunks read back from
        the store as written, batch by batch, so a failure midway leaves it describing exactly what the store holds."""
        try:
            todo = [*plan["add"], *plan["update"]]
            for i in range(0, len(todo), self.batch_size):
                self._write(todo[i : i + self.batch_size])
            if plan["delete"]:
                self.store.delete(plan["delete"])
                for cid in plan["delete"]:
                    self.ledger.pop(cid, None)
                    self.docs.pop(cid, None)
        finally:
            self._refresh()  # also after a failure: BM25 and the cache must never outlive the state they were built from

    def _write(self, batch: list[Document]) -> None:
        ids = [c.metadata["chunk_id"] for c in batch]
        try:
            self.store.add_documents(batch, ids=ids)
        except Exception:
            with suppress(Exception):  # best effort: no half-written NEW chunks the ledger does not know about
                self.store.delete([i for i in ids if i not in self.ledger])
            raise
        stored = {d.id: content_hash(d) for d in self.store.get_by_ids(ids)}
        missing = []
        for cid, chunk in zip(ids, batch):
            if stored.get(cid) == content_hash(chunk):
                self.ledger[cid], self.docs[cid] = content_hash(chunk), chunk
            else:
                missing.append(cid)
        if missing:
            raise IndexMismatch(f"{len(missing)}/{len(batch)} chunks are not in the store as written "
                                f"(did the embedder return fewer vectors than documents?): {missing}")

    def _refresh(self) -> None:
        self.bm25, self.cache = BM25(list(self.docs.values())), {}

    def search(self, query: str, roles: set[str], k: int = 3) -> dict[str, list[Document]]:
        key = (query, frozenset(roles), k)
        if key not in self.cache:
            keep = acl_filter(roles)
            self.cache[key] = {"vector": self.store.similarity_search(query, k=k, filter=keep),
                               "bm25": self.bm25.search(query, k=k, doc_filter=keep)}
        return self.cache[key]
