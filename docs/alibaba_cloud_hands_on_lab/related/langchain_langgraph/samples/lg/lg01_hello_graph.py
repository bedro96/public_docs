"""lg01 - Hello graph: the smallest useful LangGraph (StateGraph + TypedDict state).

Concept: a graph = shared *state* (TypedDict) + *nodes* (functions: state -> partial update) + *edges*.
A node returns only the keys it changes; LangGraph merges them into the state (default reducer = overwrite).
`compile()` turns the builder into a Runnable (invoke / stream / batch / ainvoke ...).

Run:      cd samples && . .venv/bin/activate && python lg/lg01_hello_graph.py
Expected: state printed after every step ("values"), then per-node updates, then final dict.
          e.g. final -> {'name': 'Ada Lovelace', 'greeting': 'Hello, Ada Lovelace!', 'shout': 'HELLO, ADA LOVELACE!'}
Status:   deterministic, no LLM -> Mock-tested (offline) - no Foundry call needed.
"""

from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class State(TypedDict):
    name: str
    greeting: str
    shout: str


class In(TypedDict):  # what callers may send in
    name: str


class Out(TypedDict):  # what callers get back
    shout: str


def clean(state: State) -> dict:
    """Node = plain function; return ONLY the keys you change."""
    return {"name": state["name"].strip().title()}


def greet(state: State) -> dict:
    return {"greeting": f"Hello, {state['name']}!"}


def shout(state: State) -> dict:
    return {"shout": state["greeting"].upper()}


def build(**schemas):
    """clean -> greet -> shout. `schemas` may pass input_schema= / output_schema= (see build_io)."""
    b = StateGraph(State, **schemas)
    b.add_node(clean)  # node name defaults to the function name
    b.add_node("greet", greet)  # or give an explicit name
    b.add_node(shout)
    b.add_edge(START, "clean")  # START / END are virtual nodes
    b.add_edge("clean", "greet")
    b.add_edge("greet", "shout")
    b.add_edge("shout", END)
    return b.compile(name="hello")


def build_io():
    """Same graph, but with a narrow public API: In -> Out (internal keys stay private)."""
    return build(input_schema=In, output_schema=Out)


def graphs() -> dict:
    return {"lg01_hello": build(), "lg01_hello_io": build_io()}


if __name__ == "__main__":
    graph = build()
    print("== stream_mode='values': full state after each step ==")
    for step, state in enumerate(graph.stream({"name": "  ada lovelace "}, stream_mode="values")):
        print(f"step {step}: {state}")

    print("== stream_mode='updates': what each node returned ==")
    for update in graph.stream({"name": "  ada lovelace "}, stream_mode="updates"):
        print(update)

    print("== invoke: final state ==")
    print(graph.invoke({"name": "  ada lovelace "}))

    print("== invoke(version='v2'): typed GraphOutput(value, interrupts) ==")
    out = graph.invoke({"name": "grace hopper"}, version="v2")
    print(type(out).__name__, out.value, out.interrupts)

    print("== input_schema / output_schema narrow the public API ==")
    print(build_io().invoke({"name": "alan turing"}))

    print("== batch: graph is a Runnable ==")
    print([r["shout"] for r in graph.batch([{"name": "a"}, {"name": "b"}])])
    print("nodes:", list(graph.get_graph().nodes))
