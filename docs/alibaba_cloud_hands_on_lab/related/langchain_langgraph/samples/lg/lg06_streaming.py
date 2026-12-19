"""lg06 - Streaming: stream modes, typed `version="v2"` parts, custom events, subgraph streaming, experimental v3.

Concepts
  * stream_mode: values (full state/step) | updates (per-node delta) | messages ((chunk, meta) LLM tokens) |
    custom (anything a node writes via `get_stream_writer()`) | debug (= checkpoints + tasks) | checkpoints | tasks.
  * `stream(..., version="v2")` (new in 1.x): EVERY part is a dict `{"type", "ns", "data"}` - same shape for every mode, so you can
    pass a list of modes and branch on part["type"]. v1 (default) yields bare chunks, or (mode, chunk) tuples for a list of modes.
  * `subgraphs=True` adds the namespace `ns` (e.g. ('research:<task-id>',)) so you can tell which (sub)graph emitted a part.
  * `stream_events(version="v3")` (experimental, LangChainBetaWarning): caller-driven projections run.messages / run.values /
    run.output; each message exposes `.text` deltas, `.node`, `.output_message`.

Run:      cd samples && . .venv/bin/activate && [export FOUNDRY_OPENAI_BASE_URL=...] python lg/lg06_streaming.py
Expected: custom events from plan + the inner subgraph, token stream of the final answer, parts grouped by type.
Status:   Live-tested (gpt-6-astra token streaming) when FOUNDRY_OPENAI_BASE_URL is set, else Mock (scripted model).
"""

import operator
import warnings
from collections import Counter
from typing import Annotated, Any, TypedDict

from _fakes import ScriptedChatModel, ai, get_llm
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph


class Sub(TypedDict):
    topic: str
    notes: Annotated[list[str], operator.add]


class S(Sub):  # shares `topic` and `notes` with the subgraph -> a compiled graph can be a node directly
    answer: str


def build_sub():
    def search(s: Sub) -> dict:
        get_stream_writer()({"stage": "search", "topic": s["topic"]})  # custom event from inside the subgraph
        return {"notes": [f"{s['topic']} fact 1", f"{s['topic']} fact 2"]}

    def rank(s: Sub) -> dict:
        return {"notes": [f"ranked {len(s['notes'])} notes"]}

    return StateGraph(Sub).add_node(search).add_node(rank).add_edge(START, "search").add_edge("search", "rank").compile()


def build(llm: Any, saver=None):
    def plan(s: S) -> dict:
        get_stream_writer()({"stage": "plan"})  # no-op unless stream_mode includes "custom"
        return {"notes": []}

    def answer(s: S) -> dict:
        return {"answer": llm.invoke(f"One short sentence about {s['topic']}. Notes: {s['notes']}").text}

    b = StateGraph(S).add_node(plan).add_node("research", build_sub()).add_node(answer)
    b.add_edge(START, "plan").add_edge("plan", "research").add_edge("research", "answer").add_edge("answer", END)
    return b.compile(checkpointer=saver)


def mock_responder(msgs):
    return ai("LangGraph streams state, tokens and custom events.")


def graphs() -> dict:
    return {"lg06_stream_parent": build(ScriptedChatModel(responder=mock_responder))}  # always the fake: diagrams/tests stay offline


if __name__ == "__main__":
    llm, label = get_llm(mock_responder)
    print("run mode:", label)
    g, inp = build(llm, InMemorySaver()), {"topic": "streaming", "notes": []}
    cfg = {"configurable": {"thread_id": "s1"}}

    print("== v2 typed parts, several modes at once, subgraphs=True ==")
    counts, tokens = Counter(), []
    for part in g.stream(inp, cfg, stream_mode=["updates", "custom", "messages", "debug"], subgraphs=True, version="v2"):
        counts[part["type"]] += 1
        where = "/".join(n.split(":")[0] for n in part["ns"]) or "root"  # 'research:<task-id>' -> 'research'
        if part["type"] == "custom":
            print(f"  custom   from {where:8} {part['data']}")
        elif part["type"] == "updates":
            print(f"  updates  from {where:8} nodes={list(part['data'])}")
        elif part["type"] == "messages":
            tokens.append(part["data"][0].text)  # data = (chunk, metadata)
    print("  part counts:", dict(counts), "| streamed answer:", "".join(tokens).strip()[:100])

    print("== v1 (default) shapes ==")
    print("  values  :", [list(c) for c in g.stream(inp, {"configurable": {"thread_id": "s2"}}, stream_mode="values")][-1])
    first = next(iter(g.stream(inp, {"configurable": {"thread_id": "s3"}}, stream_mode=["custom", "updates"])))
    print("  list of modes -> tuple:", first)

    print("== v3 (experimental) ==")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # LangChainBetaWarning
        run = g.stream_events(inp, {"configurable": {"thread_id": "s4"}}, version="v3")
        for msg in run.messages:
            print(f"  message from node={msg.node!r}:", "".join(msg.text).strip()[:80])
        print("  output keys:", list(run.output))
