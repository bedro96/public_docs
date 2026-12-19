"""Fan-out / fan-in: Send for map-reduce over documents (cheap model), static parallel branches, concurrency control."""
import json
import operator
from pathlib import Path
from typing import Annotated, TypedDict

from langchain_core.rate_limiters import InMemoryRateLimiter
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy, Send
from openai import RateLimitError

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

MEMOS = Path(__file__).resolve().parents[1] / "data" / "ch08" / "memos.json"
# 429 is the one error worth retrying with backoff; a ValueError would just fail three times
DEFAULT_RETRY = RetryPolicy(max_attempts=4, initial_interval=1.0, retry_on=RateLimitError)


class State(TypedDict):
    docs: list[dict]
    summaries: Annotated[list[dict], operator.add]  # parallel writers: the reducer concatenates instead of overwriting
    report: str


def build_map_reduce(cheap_llm, writer_llm, retry: RetryPolicy = DEFAULT_RETRY):
    def fan_out(state: State) -> list[Send] | str:
        if not state["docs"]:
            return "no_docs"  # an empty Send list would end the run right here: `reduce` never runs and `report` is never written
        return [Send("summarize", {"doc": d}) for d in state["docs"]]  # one task per doc; payload is NOT the graph state

    def summarize(payload: dict) -> dict:
        d = payload["doc"]
        reply = cheap_llm.invoke([("system", "메모를 한국어 한 문장으로 요약하세요."), ("user", d["text"])])
        return {"summaries": [{"id": d["id"], "title": d["title"], "summary": reply.content.strip()}]}

    def reduce(state: State) -> dict:
        lines = "\n".join(f"- {s['title']}: {s['summary']}" for s in sorted(state["summaries"], key=lambda s: s["id"]))
        reply = writer_llm.invoke([("system", "요약 목록을 3문장 이내 주간 공지로 합치세요."), ("user", lines)])
        return {"report": reply.content.strip()}

    g = StateGraph(State)
    g.add_node("summarize", summarize, retry_policy=retry)
    g.add_node("reduce", reduce)
    g.add_node("no_docs", lambda s: {"report": "요약할 문서가 없습니다."})  # no model call, no cost
    g.add_conditional_edges(START, fan_out, ["summarize", "no_docs"])
    g.add_edge("summarize", "reduce")  # runs once, after every Send task has finished
    g.add_edge("reduce", END)
    g.add_edge("no_docs", END)
    return g.compile()


class Branches(TypedDict):
    text: str
    tone: str
    keywords: str
    merged: str


def build_branches(llm):
    """Two independent nodes leave START in the same superstep; `merge` waits for both."""
    g = StateGraph(Branches)
    g.add_node("tone", lambda s: {"tone": llm.invoke(f"긍정/부정/중립 중 하나로만 답하세요: {s['text']}").content.strip()})
    g.add_node("keywords", lambda s: {"keywords": llm.invoke(f"핵심 단어 3개를 쉼표로만 답하세요: {s['text']}").content.strip()})
    g.add_node("merge", lambda s: {"merged": f"{s['tone']} | {s['keywords']}"})
    g.add_edge(START, "tone")
    g.add_edge(START, "keywords")
    g.add_edge(["tone", "keywords"], "merge")
    g.add_edge("merge", END)
    return g.compile()


def paced(rpm: int) -> InMemoryRateLimiter:
    """`max_concurrency` caps calls IN FLIGHT, not calls per minute: a model that answers in 1s lets 3 slots send 180 calls a minute.
    A time-based limiter on the model is what keeps a 60-RPM snapshot under its limit: get_chat_model("cheap", rate_limiter=paced(48))."""
    return InMemoryRateLimiter(requests_per_second=rpm / 60, check_every_n_seconds=0.05, max_bucket_size=1)


def demo(cheap_llm, writer_llm, max_concurrency: int = 3) -> None:
    docs = json.loads(MEMOS.read_text(encoding="utf-8"))
    out = build_map_reduce(cheap_llm, writer_llm).invoke({"docs": docs, "summaries": []}, {"max_concurrency": max_concurrency})
    print(f"{len(out['summaries'])} summaries -> report:\n{out['report']}")
    print(build_branches(cheap_llm).invoke({"text": docs[1]["text"]})["merged"])


def main() -> None:
    try:
        cheap, writer = get_chat_model("cheap"), get_chat_model("chat")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(cheap, writer)


if __name__ == "__main__":
    main()
