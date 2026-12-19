"""lg09 - Functional API: `@entrypoint` + `@task` - the same workflow as a plain Python function.

Concepts
  * `@task` = a unit of work whose RESULT is checkpointed; calling it returns a future (starts immediately -> parallelism).
  * `@entrypoint(checkpointer=...)` = the workflow function; it compiles to the same Pregel runtime as a StateGraph
    (invoke / stream / get_state / interrupt / Command(resume=) all work), but control flow is ordinary `for` / `if` / `while`.
  * On resume (after interrupt or crash) the entrypoint re-runs from the top, but finished tasks return their saved result.
  * `previous` (+ `entrypoint.final(value=, save=)`) gives per-thread short-term memory without declaring a state schema.
  * Choose GRAPH API when you want explicit nodes/edges, a drawable topology, per-node policies, shared typed state, or when
    non-authors must read the flow. Choose FUNCTIONAL API for a few steps with dynamic control flow you already write in Python,
    minimal rewrite of existing code, and no need for a diagram. They interoperate (a graph can call an entrypoint and vice versa).

Run:      cd samples && . .venv/bin/activate && python lg/lg09_functional_api.py
Expected: graph result == functional result; after resume the fetch tasks are NOT re-run (calls stay 3); memory 5 -> 12.
Status:   deterministic, no LLM -> Mock-tested (offline).
"""

import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.func import entrypoint, task
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, Send, interrupt

CALLS: list[str] = []  # which tasks really ran


# --- the graph version (Send map-reduce) ---------------------------------------------------------
class G(TypedDict):
    topics: list[str]
    facts: Annotated[list[str], operator.add]
    summary: str


def build_graph():
    def fan(s: G) -> list[Send]:
        return [Send("fetch", {"topic": t}) for t in s["topics"]]

    b = StateGraph(G)
    b.add_node("fetch", lambda s: {"facts": [f"{s['topic']}-fact"]})
    b.add_node("join", lambda s: {"summary": ", ".join(sorted(s["facts"]))})
    b.add_conditional_edges(START, fan, ["fetch"]).add_edge("fetch", "join").add_edge("join", END)
    return b.compile()


# --- the functional version: same behaviour, plain Python ----------------------------------------
@task
def fetch(topic: str) -> str:
    CALLS.append(topic)
    return f"{topic}-fact"


@entrypoint()
def summarize(topics: list[str]) -> str:
    futures = [fetch(t) for t in topics]  # all started at once -> run in parallel
    return ", ".join(sorted(f.result() for f in futures))  # .result() = wait for it


@entrypoint(checkpointer=InMemorySaver())  # a checkpointer is what makes interrupt()/resume possible
def publish(topics: list[str]) -> dict:
    facts = [f.result() for f in [fetch(t) for t in topics]]
    approved = interrupt({"question": f"Publish {len(facts)} facts?"})  # pause for a human
    return {"facts": facts, "published": approved}


@entrypoint(checkpointer=InMemorySaver())
def running_total(n: int, *, previous: int | None = None):
    total = (previous or 0) + n
    return entrypoint.final(value=f"total={total}", save=total)  # value = returned to caller, save = next `previous`


def graphs() -> dict:
    return {"lg09_graph_version": build_graph(), "lg09_entrypoint": summarize, "lg09_entrypoint_hitl": publish}


if __name__ == "__main__":
    topics = ["a", "b", "c"]
    print("graph      :", build_graph().invoke({"topics": topics, "facts": []})["summary"])
    print("functional :", summarize.invoke(topics))

    CALLS.clear()
    cfg = {"configurable": {"thread_id": "p1"}}
    paused = publish.invoke(topics, cfg)
    print("paused     :", paused["__interrupt__"][0].value, "| task calls:", len(CALLS))
    print("resumed    :", publish.invoke(Command(resume=True), cfg), "| task calls:", len(CALLS), "(unchanged: results were checkpointed)")

    mem = {"configurable": {"thread_id": "m1"}}
    print("memory     :", running_total.invoke(5, mem), "->", running_total.invoke(7, mem))
    print("same Pregel:", type(summarize).__name__, "- stream:", list(summarize.stream(["z"], stream_mode="updates")))
