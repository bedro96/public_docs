"""lg03 - Parallel branches (fan-out / fan-in), super-steps, `defer=True`, and the Send API (map-reduce).

Concepts
  * Super-step: all nodes triggered in the same round run in parallel; their writes are merged by reducers together,
    then the next round starts. Branches of different length therefore reach a join node in DIFFERENT rounds.
  * Fan-in options: `add_edge(["a2", "b"], "join")` waits for ALL listed nodes; `add_node("join", fn, defer=True)` runs the
    node only when nothing else is pending (end of the run) - both make `join` fire exactly once.
  * Send(node, private_input): dynamic fan-out chosen at run time (map-reduce); every Send is its own task with its own input.

Run:      cd samples && . .venv/bin/activate && python lg/lg03_parallel_send.py
Expected: per-super-step node lists; join runs twice with plain edges but once with list-edge / defer;
          4 sleeping workers finish in ~0.2s (parallel), summary 'APPLE|BANANA|CHERRY|DATE'.
Status:   deterministic, no LLM -> Mock-tested (offline). `defer` exists in langgraph 1.2.24 (verified by running it).
"""

import operator
import time
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send


class S(TypedDict):
    log: Annotated[list[str], operator.add]


def _node(name: str):
    def fn(state: S) -> dict:
        return {"log": [name]}

    return fn


def build_fan(mode: str = "plain"):
    """START -> a -> a2 and START -> b (b is a shorter branch). mode: plain | list | defer."""
    b = StateGraph(S)
    for name in ("a", "a2", "b"):
        b.add_node(name, _node(name))
    b.add_node("join", _node("join"), defer=(mode == "defer"))
    b.add_edge(START, "a").add_edge(START, "b").add_edge("a", "a2")
    if mode == "list":
        b.add_edge(["a2", "b"], "join")  # wait for both
    else:
        b.add_edge("a2", "join").add_edge("b", "join")
    return b.add_edge("join", END).compile()


def supersteps(graph) -> dict[int, list[str]]:
    """Group task starts by super-step using stream_mode='debug' (v2 parts)."""
    steps: dict[int, list[str]] = {}
    for part in graph.stream({"log": []}, stream_mode="debug", version="v2"):
        if part["data"]["type"] == "task":
            steps.setdefault(part["data"]["step"], []).append(part["data"]["payload"]["name"])
    return steps


class MR(TypedDict):
    topics: list[str]
    results: Annotated[list[str], operator.add]  # reducer collects every worker's output
    summary: str


class WorkerInput(TypedDict):  # a Send carries its OWN input, it need not match the graph state
    topic: str


def build_map_reduce(delay: float = 0.2):
    def fan_out(state: MR) -> list[Send]:  # conditional-edge function returning Sends = map step
        return [Send("work", {"topic": t}) for t in state["topics"]]

    def work(inp: WorkerInput) -> dict:
        time.sleep(delay)  # stand-in for an LLM / API call
        return {"results": [inp["topic"].upper()]}

    def reduce_(state: MR) -> dict:
        return {"summary": "|".join(sorted(state["results"]))}

    b = StateGraph(MR).add_node("work", work).add_node("reduce", reduce_)
    b.add_conditional_edges(START, fan_out, ["work"])  # 3rd arg = possible targets (for the diagram)
    b.add_edge("work", "reduce").add_edge("reduce", END)
    return b.compile()


def graphs() -> dict:
    return {"lg03_fan_list": build_fan("list"), "lg03_map_reduce": build_map_reduce()}


if __name__ == "__main__":
    for mode in ("plain", "list", "defer"):
        g = build_fan(mode)
        print(f"{mode:5} log={g.invoke({'log': []})['log']}  steps={supersteps(g)}")

    g = build_map_reduce()
    t0 = time.perf_counter()
    out = g.invoke({"topics": ["apple", "banana", "cherry", "date"], "results": []})
    print(f"map-reduce: {out['summary']}  ({time.perf_counter() - t0:.2f}s for 4 x 0.2s workers)")
    print("empty fan-out:", g.invoke({"topics": [], "results": []}))
