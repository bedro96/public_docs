"""Step 7 - rerank: retrieve 20 candidates cheaply, let qwen3-rerank pick the best 4.

Live with a key, or `--mock` (the fake rerank endpoint scores by character-bigram overlap, so it shows the wiring, not real quality).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import build_store, estimate_tokens, get_backends, load_chunks, load_eval, retrieval_metrics, run_main, wants_mock  # noqa: E402
from hybrid import BM25, hybrid_search  # noqa: E402
from langchain_core.documents import Document  # noqa: E402

RERANK_PER_1M = 0.10  # USD, qwen3-rerank (research/R2_facts.json)
FETCH_K, TOP_N = 20, 4


def retrieve_then_rerank(store, reranker, question: str, fetch_k: int = FETCH_K) -> list[Document]:
    """Documents come back best-first with metadata["relevance_score"]. top_n lives on the reranker object."""
    candidates = store.similarity_search(question, k=fetch_k)
    return reranker.compress_documents(candidates, question)


def rerank_cost(question: str, candidates: list[Document]) -> tuple[int, float]:
    """Billed tokens = query tokens x number of documents + document tokens."""
    q_tokens = estimate_tokens(len(question))
    doc_tokens = sum(estimate_tokens(len(d.page_content)) for d in candidates)
    tokens = q_tokens * len(candidates) + doc_tokens
    return tokens, tokens * RERANK_PER_1M / 1e6


def main() -> None:
    backends = get_backends(wants_mock(), top_n=TOP_N)
    chunks, items = load_chunks(), load_eval()
    store, bm25 = build_store(backends.embeddings, chunks), BM25(chunks)
    question = "해외 출장 숙박비 한도는 얼마인가요?"
    reranked = retrieve_then_rerank(store, backends.reranker, question)
    print(f"Q. {question}")
    for d in reranked:
        print(f"  {d.metadata['relevance_score']:.4f}  {d.metadata['chunk_id']}")
    tokens, cost = rerank_cost(question, store.similarity_search(question, k=FETCH_K))
    print(f"리랭크 1회: 문서 {FETCH_K}개 ~ {tokens:,} 토큰 = ${cost:.5f}")

    searchers = {
        "vector top4": lambda q: store.similarity_search(q, k=4),
        "vector 20 -> rerank 4": lambda q: retrieve_then_rerank(store, backends.reranker, q),
        "hybrid 20 -> rerank 4": lambda q: backends.reranker.compress_documents(hybrid_search(store, bm25, q, k=FETCH_K), q),
    }
    print("\nhit@1 / hit@4 / MRR")
    for name, search in searchers.items():
        m = retrieval_metrics(search, items)
        print(f"  {name:<22} {m['hit@1']:.2f} / {m['hit@4']:.2f} / {m['mrr']:.3f}")
    print("\n점수는 한 번의 요청 안에서만 비교하세요. 다른 질문·다른 후보 묶음의 점수와 비교하거나 고정 임계값으로 쓰면 안 됩니다.")
    if backends.fake:
        sent = backends.fake.requests[-1]
        print(f"마지막 요청: {sent['path']}  model={sent['json']['model']}  documents={len(sent['json']['documents'])}  top_n={sent['json']['top_n']}")


if __name__ == "__main__":
    run_main(main)
