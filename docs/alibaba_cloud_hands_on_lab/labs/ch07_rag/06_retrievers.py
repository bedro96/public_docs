"""Step 6a - retrievers: plain similarity, MMR (diversity) and a score threshold ("not found" detection).

Needs embeddings: live with DASHSCOPE_API_KEY, or `--mock` for FakeDashScope.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import build_store, get_backends, load_chunks, run_main, wants_mock  # noqa: E402
from langchain_core.embeddings import Embeddings  # noqa: E402
from langchain_core.vectorstores import InMemoryVectorStore  # noqa: E402

QUESTIONS = ["비밀번호는 몇 자 이상이어야 하나요?", "한빛전자의 작년 영업이익은 얼마였나요?"]  # 2nd one is not in the corpus


def sources(docs) -> list[str]:
    return [d.metadata["chunk_id"] for d in docs]


def compare_modes(store: InMemoryVectorStore, question: str) -> dict[str, list[str]]:
    """MMR re-ranks the top fetch_k by `lambda_mult * relevance - (1 - lambda_mult) * similarity-to-already-picked`."""
    return {
        "similarity k=4": sources(store.similarity_search(question, k=4)),
        "MMR lambda=0.5": sources(store.max_marginal_relevance_search(question, k=4, fetch_k=20, lambda_mult=0.5)),
        "MMR lambda=0.2": sources(store.max_marginal_relevance_search(question, k=4, fetch_k=20, lambda_mult=0.2)),
    }


def with_threshold(store: InMemoryVectorStore, question: str, k: int = 4, threshold: float = 0.6):
    """Scores are cosine similarities for InMemoryVectorStore (higher = closer). Returns (hits above threshold, best score)."""
    scored = store.similarity_search_with_score(question, k=k)
    return [(d, s) for d, s in scored if s >= threshold], (scored[0][1] if scored else 0.0)


def main() -> None:
    embeddings: Embeddings = get_backends(wants_mock()).embeddings
    store = build_store(embeddings, load_chunks())
    for q in QUESTIONS:
        print(f"\nQ. {q}")
        for mode, ids in compare_modes(store, q).items():
            print(f"  {mode:<15}: {ids}")
        hits, best = with_threshold(store, q)
        print(f"  최고 점수 {best:.3f} -> 임계값 0.6 이상 {len(hits)}건")
    print("\n점수의 절대값은 임베딩 모델마다 다릅니다. 임계값은 eval.jsonl 의 '없음' 질문과 '있음' 질문 점수를 모아 정하세요.")


if __name__ == "__main__":
    run_main(main)
