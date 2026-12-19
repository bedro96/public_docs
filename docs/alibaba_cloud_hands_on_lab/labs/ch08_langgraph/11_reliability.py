"""Reliability: RetryPolicy, CachePolicy, node timeout (async), error_handler fallback, recursion limit."""
import asyncio
import operator
from typing import Annotated, TypedDict

from langgraph.cache.memory import InMemoryCache
from langgraph.errors import GraphRecursionError, NodeError, NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.types import CachePolicy, RetryPolicy

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model


class Transient(Exception):
    """Stands in for 429 / 5xx / network resets that are worth retrying."""


class State(TypedDict):
    q: str
    a: str
    log: Annotated[list[str], operator.add]


def retry_graph(llm, fail_times: int, counter: dict):
    def flaky(state: State) -> dict:
        counter["calls"] += 1
        if counter["calls"] <= fail_times:
            raise Transient("429 Too Many Requests")
        return {"a": llm.invoke(state["q"]).content}

    policy = RetryPolicy(max_attempts=3, initial_interval=0.01, backoff_factor=2.0, jitter=False, retry_on=Transient)
    g = StateGraph(State)
    g.add_node("ask", flaky, retry_policy=policy)  # never retry on ValueError & co. - only on what is transient
    g.add_edge(START, "ask")
    g.add_edge("ask", END)
    return g.compile()


def cached_graph(llm, counter: dict):
    def ask(state: State) -> dict:
        counter["calls"] += 1
        return {"a": llm.invoke(state["q"]).content}

    g = StateGraph(State)
    g.add_node("ask", ask, cache_policy=CachePolicy(key_func=lambda s: s["q"], ttl=60))  # same question -> no model call
    g.add_edge(START, "ask")
    g.add_edge("ask", END)
    return g.compile(cache=InMemoryCache())


def timeout_graph(timeout: float, max_attempts: int = 1):
    async def slow(state: State) -> dict:  # timeouts are only enforced for async nodes
        await asyncio.sleep(1.0)
        return {"a": "너무 늦은 답"}

    g = StateGraph(State)
    g.add_node("slow", slow, timeout=timeout, retry_policy=RetryPolicy(max_attempts=max_attempts, initial_interval=0.01, jitter=False))
    g.add_edge(START, "slow")
    g.add_edge("slow", END)
    return g.compile()


def fallback_graph(llm):
    def risky(state: State) -> dict:
        raise ValueError("모델 응답 형식 오류")

    def fallback(state: State, error: NodeError) -> dict:  # the NodeError annotation is what makes LangGraph inject it
        return {"a": f"죄송합니다. 지금은 답변할 수 없습니다. ({type(error.error).__name__})", "log": ["fallback"]}

    g = StateGraph(State)
    g.add_node("risky", risky, error_handler=fallback)
    g.add_edge(START, "risky")
    g.add_edge("risky", END)
    return g.compile()


def loop_graph():
    def spin(state: State) -> dict:
        return {"log": ["tick"]}

    g = StateGraph(State)
    g.add_node("spin", spin)
    g.add_edge(START, "spin")
    g.add_conditional_edges("spin", lambda s: "spin")  # never says END
    return g.compile()


def demo(llm) -> None:
    c = {"calls": 0}
    print("retry   :", retry_graph(llm, fail_times=2, counter=c).invoke({"q": "안녕"})["a"], "| attempts:", c["calls"])
    c = {"calls": 0}
    app = cached_graph(llm, c)
    app.invoke({"q": "같은 질문"})
    app.invoke({"q": "같은 질문"})
    print("cache   : node ran", c["calls"], "time(s) for 2 identical requests")
    try:
        asyncio.run(timeout_graph(0.2).ainvoke({"q": "?"}))
    except NodeTimeoutError as exc:
        print("timeout :", exc)
    print("fallback:", fallback_graph(llm).invoke({"q": "?"})["a"])
    try:
        loop_graph().invoke({"q": "?"}, {"recursion_limit": 5})
    except GraphRecursionError as exc:
        print("loop    :", str(exc).splitlines()[0])


def main() -> None:
    try:
        llm = get_chat_model("cheap")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(llm)


if __name__ == "__main__":
    main()
