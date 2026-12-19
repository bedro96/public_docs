"""lg02 - Reducers, conditional edges, loops and Command routing.

Concepts
  * reducer  = `Annotated[type, fn]` on a state key: fn(old, new) decides how concurrent / repeated writes merge.
               operator.add (append / sum), add_messages (append-or-replace-by-id, RemoveMessage), custom fn, Overwrite (bypass).
  * conditional edge = `add_conditional_edges(src, fn[, path_map])`; fn returns the next node name(s).
               A `Literal[...]` return annotation replaces the path map (and feeds the diagram).
  * loop     = a conditional edge that points back; `recursion_limit` (config) is the safety net -> GraphRecursionError.
               NB: the default limit in 1.2.24 is 10007 (env LANGGRAPH_DEFAULT_RECURSION_LIMIT), so always set it yourself.
  * Command  = a node returns `Command(update=..., goto=...)`: state update + routing in one step (no edge needed).

Run:      cd samples && . .venv/bin/activate && python lg/lg02_reducers_edges.py
Expected: reducers total=11/log=['tidied']/best=5; router ['small','big',None]; path map ['even','odd']; loop trail [1,2,3];
          GraphRecursionError text; Command ['decided->a','decided->b']; add_messages replace-by-id; InvalidUpdateError text.
Status:   deterministic, no LLM -> Mock-tested (offline).
"""

import operator
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AIMessage, AnyMessage, HumanMessage, RemoveMessage
from langgraph.errors import GraphRecursionError, InvalidUpdateError
from langgraph.graph import END, START, StateGraph, add_messages
from langgraph.types import Command, Overwrite


def biggest(old: int, new: int) -> int:  # custom reducer: keep the max
    return max(old, new)


class R(TypedDict):
    total: Annotated[int, operator.add]  # sum of every write
    log: Annotated[list[str], operator.add]  # concatenation
    best: Annotated[int, biggest]  # custom
    last: int  # no reducer = overwrite; only ONE node may write it per super-step
    msgs: Annotated[list[AnyMessage], add_messages]  # message list semantics


def build_reducers():
    def left(s: R) -> dict:
        return {"total": 1, "log": ["left"], "best": 5, "last": 1, "msgs": [AIMessage("L", id="a")]}

    def right(s: R) -> dict:  # runs in the SAME super-step as `left` -> reducers merge both writes
        return {"total": 10, "log": ["right"], "best": 3, "msgs": [AIMessage("R", id="b")]}

    def tidy(s: R) -> dict:
        return {"msgs": [RemoveMessage(id="a")], "log": Overwrite(["tidied"])}  # Overwrite skips the log reducer

    b = StateGraph(R).add_node(left).add_node(right).add_node(tidy)
    b.add_edge(START, "left").add_edge(START, "right")
    b.add_edge(["left", "right"], "tidy").add_edge("tidy", END)
    return b.compile()


class Route(TypedDict):
    n: int
    out: str


def build_router():
    def pick(s: Route) -> Literal["small", "big", "__end__"]:  # Literal return = implicit path map
        return END if s["n"] < 0 else ("small" if s["n"] < 10 else "big")

    b = StateGraph(Route)
    b.add_node("start", lambda s: {})
    b.add_node("small", lambda s: {"out": "small"})
    b.add_node("big", lambda s: {"out": "big"})
    b.add_edge(START, "start").add_conditional_edges("start", pick)
    b.add_edge("small", END).add_edge("big", END)
    return b.compile()


def build_router_pathmap():
    """Same idea with an explicit path map: fn returns a *label*, the dict maps it to a node."""
    b = StateGraph(Route)
    b.add_node("even", lambda s: {"out": "even"}).add_node("odd", lambda s: {"out": "odd"})
    b.add_conditional_edges(START, lambda s: "e" if s["n"] % 2 == 0 else "o", {"e": "even", "o": "odd"})
    b.add_edge("even", END).add_edge("odd", END)
    return b.compile()


class Loop(TypedDict):
    n: int
    trail: Annotated[list[int], operator.add]


def build_loop(stop_at: int = 3):
    def inc(s: Loop) -> dict:
        return {"n": s["n"] + 1, "trail": [s["n"] + 1]}

    def again(s: Loop) -> Literal["inc", "__end__"]:
        return "inc" if s["n"] < stop_at else END

    return StateGraph(Loop).add_node(inc).add_edge(START, "inc").add_conditional_edges("inc", again).compile()


def build_command():
    def decide(s: Route) -> Command[Literal["a", "b"]]:  # the annotation lets draw_mermaid() show both targets
        return Command(update={"out": "decided"}, goto="a" if s["n"] % 2 == 0 else "b")

    b = StateGraph(Route).add_node(decide)
    b.add_node("a", lambda s: {"out": s["out"] + "->a"}).add_node("b", lambda s: {"out": s["out"] + "->b"})
    b.add_edge(START, "decide").add_edge("a", END).add_edge("b", END)
    return b.compile()


def build_conflict():
    """Two parallel nodes write a key WITHOUT a reducer -> InvalidUpdateError (add a reducer to fix)."""
    b = StateGraph(Route).add_node("p", lambda s: {"out": "p"}).add_node("q", lambda s: {"out": "q"})
    return b.add_edge(START, "p").add_edge(START, "q").compile()


def graphs() -> dict:
    return {"lg02_reducers": build_reducers(), "lg02_router": build_router(), "lg02_loop": build_loop(),
            "lg02_command": build_command()}


if __name__ == "__main__":
    out = build_reducers().invoke({"total": 0, "log": [], "best": 0, "last": 0, "msgs": []})
    print("reducers :", {**out, "msgs": [m.content for m in out["msgs"]]})  # msg 'L' was removed by tidy
    r = build_router()
    print("router   :", [r.invoke({"n": n}).get("out") for n in (3, 30, -1)], "(-1 -> END, no 'out')")
    print("path map :", [build_router_pathmap().invoke({"n": n})["out"] for n in (2, 3)])
    print("loop     :", build_loop().invoke({"n": 0, "trail": []}))
    try:
        build_loop(stop_at=10**6).invoke({"n": 0, "trail": []}, {"recursion_limit": 5})
    except GraphRecursionError as e:
        print("recursion:", str(e).splitlines()[0])
    print("command  :", [build_command().invoke({"n": n})["out"] for n in (2, 3)])
    edited = add_messages([HumanMessage("hi", id="1")], [HumanMessage("hi (edited)", id="1")])  # same id = replace
    print("msgs     :", [m.content for m in edited])
    try:
        build_conflict().invoke({"n": 1})
    except InvalidUpdateError as e:
        print("conflict :", str(e).splitlines()[0])
