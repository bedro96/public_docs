"""Step 1 - RAG or long context? Cost per question with the list prices in research/R2_facts.json (checked 2026-12-19).

No API call: it is pure arithmetic, so it runs without a key.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA_DIR, estimate_tokens  # noqa: E402

# USD per 1M tokens, Singapore International, non-thinking: (max input tokens of the tier, input price, output price)
TIERS = {"qwen3.7-plus": [(256_000, 0.4, 1.6), (1_000_000, 1.2, 4.8)], "qwen3.8-flash": [(1_000_000, 0.15, 0.47)]}
EMBED_PER_1M, RERANK_PER_1M = 0.07, 0.10  # text-embedding-v4, qwen3-rerank
IMPLICIT_CACHE_HIT = 0.20  # a cache hit is billed at 20% of the input price (no hit guarantee)


def llm_cost(model: str, input_tokens: int, output_tokens: int = 500, cached_ratio: float = 0.0) -> float:
    """The tier is chosen by the size of the request's input. cached_ratio is a best case, not something you can count on."""
    for limit, price_in, price_out in TIERS[model]:
        if input_tokens <= limit:
            billed_in = input_tokens * (1 - cached_ratio) + input_tokens * cached_ratio * IMPLICIT_CACHE_HIT
            return (billed_in * price_in + output_tokens * price_out) / 1e6
    raise ValueError(f"{input_tokens} tokens does not fit the 1M context window")


def rag_cost(model: str, top_k: int = 4, chunk_tokens: int = 350, rerank_docs: int = 20, doc_tokens: int = 200, query_tokens: int = 50) -> float:
    rerank_tokens = query_tokens * rerank_docs + rerank_docs * doc_tokens  # billing: query x documents + documents
    prompt = top_k * chunk_tokens + 300 + query_tokens
    return llm_cost(model, prompt) + rerank_tokens * RERANK_PER_1M / 1e6 + query_tokens * EMBED_PER_1M / 1e6


def corpus_tokens() -> int:
    return estimate_tokens(sum(len(p.read_text(encoding="utf-8")) for p in DATA_DIR.glob("*.md")))


def comparison(model: str = "qwen3.7-plus") -> list[tuple[str, int, float, float, float]]:
    rows = []
    for name, tokens in [("이 실습 코퍼스", corpus_tokens()), ("사내 위키 200K", 200_000), ("문서 창고 800K", 800_000)]:
        rows.append((name, tokens, llm_cost(model, tokens), llm_cost(model, tokens, cached_ratio=1.0), rag_cost(model)))
    return rows


def main() -> None:
    print("모델 qwen3.7-plus, 질문 1건당 비용(USD, 출력 500토큰 가정) — 토큰 수는 글자 수 x 0.87 근사")
    print("코퍼스 | 토큰 | 통째로 | 통째로+캐시(최선) | RAG(4청크+리랭크)")
    for name, tokens, full, cached, rag in comparison():
        print(f"{name} | {tokens:,} | ${full:.4f} | ${cached:.4f} | ${rag:.4f}")
    print("\n1,000건 질문이면 ->", ", ".join(f"{n}: 통째로 ${f * 1000:,.1f} / RAG ${r * 1000:,.1f}" for n, _, f, _, r in comparison()))


if __name__ == "__main__":
    main()
