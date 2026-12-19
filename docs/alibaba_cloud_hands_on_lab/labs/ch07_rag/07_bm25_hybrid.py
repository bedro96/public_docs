"""Step 6b - BM25 (keyword) + vector search fused with Reciprocal Rank Fusion.

The BM25 half runs offline. The vector and hybrid halves need embeddings: live with a key, or `--mock`.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import build_store, get_backends, load_chunks, load_eval, retrieval_metrics, run_main, wants_mock  # noqa: E402
from hybrid import BM25, hybrid_search, rrf, tokenize  # noqa: E402

EXACT = "HB-F300 필터는 몇 개월마다 교체하나요?"  # an exact product code: keyword search should shine


def show_tokens() -> None:
    for text in ["연차휴가는 며칠 전에 신청하나요", "연차휴가를 신청합니다"]:
        print(f"  {text} -> {tokenize(text)[:9]}...")
    print("  공통 토큰:", sorted(set(tokenize("연차휴가는 며칠 전에 신청하나요")) & set(tokenize("연차휴가를 신청합니다"))))


def rrf_example() -> None:
    from langchain_core.documents import Document

    def doc(i: str) -> Document:
        return Document(page_content=i, metadata={"chunk_id": i})
    fused = rrf([[doc("A"), doc("B"), doc("C")], [doc("B"), doc("D"), doc("A")]], top=4)
    print("  RRF([A,B,C], [B,D,A]) ->", [d.page_content for d in fused], "(B: 1/62+1/61, A: 1/61+1/63)")


def main() -> None:
    chunks, items = load_chunks(), load_eval()
    bm25 = BM25(chunks)
    print("1) 한국어 토큰화 (글자 bigram)")
    show_tokens()
    rrf_example()
    print(f"\n2) BM25 단독 — {EXACT}")
    for d in bm25.search(EXACT, k=2):
        print(f"  {d.metadata['chunk_id']}: {d.page_content[:60]!r}")

    print("\n3) 평가 (eval.jsonl, 답이 있는 22문항)  hit@1 / hit@4 / MRR")
    store = build_store(get_backends(wants_mock()).embeddings, chunks)
    searchers = {
        "vector": lambda q: store.similarity_search(q, k=4),
        "bm25": lambda q: bm25.search(q, k=4),
        "hybrid (RRF)": lambda q: hybrid_search(store, bm25, q, k=4),
    }
    for name, search in searchers.items():
        m = retrieval_metrics(search, items)
        print(f"  {name:<13} {m['hit@1']:.2f} / {m['hit@4']:.2f} / {m['mrr']:.3f}")
    print("\n융합이 항상 이기지는 않습니다. 둘 중 하나가 훨씬 약하면 평균이 끌어내립니다 — 직접 측정해서 고르세요.")


if __name__ == "__main__":
    run_main(main)
