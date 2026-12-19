"""lg11 - Runtime context, retry, cache, timeout and error handlers (all verified against langgraph 1.2.24).

Concepts
  * `context_schema` + `invoke(..., context=...)` + `runtime: Runtime[Ctx]` = TYPED, read-only run config (user id, db handle,
    model name). It is NOT state: never checkpointed, never changed by nodes. Replaces `config_schema` / `config["configurable"]`.
  * `RetryPolicy` on a node: re-run only that node on exceptions (backoff, `retry_on` predicate); `runtime.execution_info.node_attempt`.
  * `CachePolicy(ttl, key_func)` + `compile(cache=InMemoryCache())`: skip a node when its input was seen; stream shows `cached: True`.
  * `timeout=` / `TimeoutPolicy(run_timeout, idle_timeout, refresh_on)` -> `NodeTimeoutError`; ASYNC nodes only, sync is rejected.
  * `error_handler=` on a node (or `set_node_defaults`) = graph-level fallback: handler gets `NodeError` and returns a `Command`.

Run:      cd samples && . .venv/bin/activate && python lg/lg11_runtime_context_durability.py
Expected: context -> 'hi bob'; retry succeeds on attempt 3; cache: 2 calls for 3 invokes; timeouts raise NodeTimeoutError;
          sync+timeout -> ValueError at compile(); error handler -> 'recovered from boom: kaboom'.
Status:   deterministic, no LLM -> Mock-tested (offline).
"""

import asyncio
from typing import TypedDict

from langgraph.cache.memory import InMemoryCache
from langgraph.errors import NodeError, NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import CachePolicy, Command, RetryPolicy, TimeoutPolicy

FAST = RetryPolicy(max_attempts=4, initial_interval=0.01, jitter=False, retry_on=ConnectionError)  # retry only ConnectionError


class Ctx(TypedDict):  # run context: typed, read-only
    user: str


class S(TypedDict, total=False):
    out: str


# 1. context -----------------------------------------------------------------------------------------
def build_context():
    def hello(s: S, runtime: Runtime[Ctx]) -> S:  # `runtime` is injected by its annotation
        return {"out": f"hi {runtime.context['user']}"}

    return StateGraph(S, context_schema=Ctx).add_node(hello).add_edge(START, "hello").add_edge("hello", END).compile()


# 2. retry -------------------------------------------------------------------------------------------
def build_retry(attempts: list[int]):
    def flaky(s: S, runtime: Runtime) -> S:
        attempts.append(runtime.execution_info.node_attempt)  # 1, 2, 3 ...
        if len(attempts) < 3:
            raise ConnectionError("temporary")
        return {"out": f"ok on attempt {attempts[-1]}"}

    return StateGraph(S).add_node("flaky", flaky, retry_policy=FAST).add_edge(START, "flaky").compile()


# 3. cache -------------------------------------------------------------------------------------------
def build_cache(calls: list[str]):
    def slow(s: dict) -> S:
        calls.append(s["q"])
        return {"out": f"answer to {s['q']}"}

    # key_func decides what counts as "the same input"; ttl in seconds (None = forever).
    # Use .get(): get_graph() (drawing) calls key_func with an EMPTY input, s["q"] would raise KeyError there.
    policy = CachePolicy(ttl=60, key_func=lambda s: repr(s.get("q")).encode())
    g = StateGraph(dict).add_node("slow", slow, cache_policy=policy).add_edge(START, "slow")
    return g.compile(cache=InMemoryCache())


# 4. timeouts (async only) ---------------------------------------------------------------------------
def build_timeout(policy, beat: bool = True):
    async def work(s: S, runtime: Runtime) -> S:
        for _ in range(4):
            await asyncio.sleep(0.1)
            if beat:
                runtime.heartbeat()  # explicit progress signal: refreshes idle_timeout (run_timeout is never refreshed)
        return {"out": "done"}

    return StateGraph(S).add_node("work", work, timeout=policy).add_edge(START, "work").compile()


# 5. error handler -----------------------------------------------------------------------------------
def build_handler():
    def boom(s: S) -> S:
        raise ValueError("kaboom")

    def handler(s: S, error: NodeError) -> Command:  # `error` is injected by its NodeError annotation
        return Command(update={"out": f"recovered from {error.node}: {error.error}"}, goto=END)

    return StateGraph(S).add_node("boom", boom, error_handler=handler).add_edge(START, "boom").compile()


def graphs() -> dict:
    return {"lg11_context": build_context(), "lg11_retry": build_retry([]), "lg11_cache": build_cache([]), "lg11_error_handler": build_handler()}


async def timeouts() -> None:
    print("run_timeout 0.15s :", end=" ")
    try:
        await build_timeout(0.15).ainvoke({})
    except NodeTimeoutError as e:
        print(f"{type(e).__name__} kind={e.kind} elapsed={e.elapsed:.2f}s")
    ok = await build_timeout(TimeoutPolicy(idle_timeout=0.25, refresh_on="heartbeat")).ainvoke({})
    print("idle 0.25s + heartbeat:", ok)  # total 0.4s > 0.25s, but progress keeps it alive
    print("idle 0.25s, no beat   :", end=" ")
    try:
        await build_timeout(TimeoutPolicy(idle_timeout=0.25), beat=False).ainvoke({})
    except NodeTimeoutError as e:
        print(f"{type(e).__name__} kind={e.kind}")


if __name__ == "__main__":
    print("context      :", build_context().invoke({}, context={"user": "bob"}))
    seen: list[int] = []
    print("retry        :", build_retry(seen).invoke({}), "attempts seen:", seen)
    calls: list[str] = []
    cached = build_cache(calls)
    print("cache        :", [cached.invoke({"q": q})["out"] for q in ("x", "x", "y")], "real calls:", calls)
    print("cache stream :", list(cached.stream({"q": "x"}, stream_mode="updates")))
    asyncio.run(timeouts())
    try:
        StateGraph(S).add_node("s", lambda s: {}, timeout=1.0).add_edge(START, "s").compile()
    except ValueError as e:
        print("sync+timeout :", str(e)[:70], "...")
    print("handler      :", build_handler().invoke({}))
