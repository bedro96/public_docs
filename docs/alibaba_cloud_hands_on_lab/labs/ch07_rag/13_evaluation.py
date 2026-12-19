"""Step 12 - evaluate: retrieval hit@k / MRR per question kind, no-answer separation, and an LLM-as-judge faithfulness check.

Live with a key, or `--mock`: FakeDashScope embeddings and a mock judge that only checks whether every number in the
answer appears in the documents (a cheap heuristic - the real judge is an LLM reading answer and documents).
"""
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import build_store, chat_kwargs, format_context, get_backends, load_chunks, load_eval, retrieval_metrics, run_main, wants_mock  # noqa: E402
from hybrid import BM25, hybrid_search  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402
from qwenlab.models import get_structured_model  # noqa: E402

JUDGE_PROMPT = ("당신은 엄격한 채점자입니다. [문서]에 근거하지 않은 사실(숫자, 날짜, 조건)이 [답변]에 하나라도 있으면 faithful=false 입니다. "
                "문서에 있는 내용만 옮겼다면 true 입니다. 답변이 '찾을 수 없습니다'이면 true 입니다.")
KNOBS = [("chunk_size / overlap", "청크가 너무 작으면 조건이 잘리고, 너무 크면 검색 잡음이 늘어납니다", "hit@4, 컨텍스트 글자 수"),
         ("k, fetch_k", "k 를 늘리면 재현율은 오르지만 프롬프트 비용과 잡음이 커집니다", "hit@k, 토큰"),
         ("hybrid 가중 / RRF k", "키워드(코드·고유명사)가 중요한 코퍼스에서 효과가 큽니다", "MRR"),
         ("rerank on/off, top_n", "1단계 후보가 충분히 넓을 때만 의미가 있습니다", "hit@1, MRR, 지연"),
         ("score 임계값", "없음 질문을 걸러 내지만 모델·코퍼스마다 값이 다릅니다", "no-answer 정확도"),
         ("프롬프트 규칙", "인용 형식·모른다고 답하기·충돌 처리 규칙", "faithfulness, 인용 검증 통과율")]


class Verdict(BaseModel):
    faithful: bool = Field(description="답변의 모든 사실이 문서에 근거하면 true")
    unsupported: list[str] = Field(default_factory=list, description="근거를 찾지 못한 문장")


def judge_faithfulness(judge, question: str, answer: str, docs: list[Document]) -> Verdict:
    result = judge.invoke(f"{JUDGE_PROMPT}\n\n[질문] {question}\n[문서]\n{format_context(docs)}\n[답변] {answer}")
    return result if isinstance(result, Verdict) else Verdict.model_validate(result)


def mock_judge(body: dict) -> dict:
    prompt = body["messages"][-1]["content"]
    doc_part, answer = prompt.rsplit("[답변]", 1)
    known = set(re.findall(r"\d+", doc_part))
    bad = [n for n in re.findall(r"\d+", answer) if n not in known]
    return {"tool_calls": [{"name": "Verdict", "arguments": {"faithful": not bad, "unsupported": [f"문서에 없는 숫자 {n}" for n in bad]}}]}


def by_kind(search, items: list[dict]) -> dict[str, dict]:
    groups = defaultdict(list)
    for item in items:
        if item["answerable"]:
            groups[item["kind"]].append(item)
    return {kind: retrieval_metrics(search, group) for kind, group in groups.items()}


def score_gap(store, items: list[dict]) -> tuple[float, float]:
    """(lowest best-score among answerable questions, highest best-score among no-answer questions). Gap > 0 -> a threshold works."""
    best = lambda q: store.similarity_search_with_score(q, k=1)[0][1]  # noqa: E731
    return min(best(i["question"]) for i in items if i["answerable"]), max(best(i["question"]) for i in items if not i["answerable"])


def main() -> None:
    mock = wants_mock()
    chunks, items = load_chunks(), load_eval()
    store, bm25 = build_store(get_backends(mock).embeddings, chunks), BM25(chunks)
    search = lambda q: hybrid_search(store, bm25, q, k=4)  # noqa: E731
    print("hybrid hit@1 / hit@4 / MRR  — 종류별")
    for kind, m in by_kind(search, items).items():
        print(f"  {kind:<15} {m['hit@1']:.2f} / {m['hit@4']:.2f} / {m['mrr']:.3f}")
    low, high = score_gap(store, items)
    print(f"\n1등 점수: 답 있는 질문 중 최저 {low:.3f}, 답 없는 질문 중 최고 {high:.3f} -> " + ("임계값으로 가를 수 있음" if low > high else "겹침: 임계값만으로는 못 거름"))

    kwargs, _ = chat_kwargs(mock, mock_judge)
    judge = get_structured_model(Verdict, **kwargs)
    question = "연차는 몇 일 부여하나요?"
    docs = search(question)
    for answer in ["1년간 80% 이상 출근하면 15일을 부여합니다.", "1년간 80% 이상 출근하면 18일을 부여합니다."]:
        v = judge_faithfulness(judge, question, answer, docs)
        print(f"판정 faithful={v.faithful} {v.unsupported} <- {answer}")
    print("\n튜닝 손잡이 | 효과 | 볼 지표")
    for knob in KNOBS:
        print(" | ".join(knob))


if __name__ == "__main__":
    run_main(main)
