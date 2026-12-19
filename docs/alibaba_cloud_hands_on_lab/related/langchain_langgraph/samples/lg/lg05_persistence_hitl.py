"""lg05 - Persistence (checkpointers), time travel, human-in-the-loop (interrupt) and durability modes.

Concepts
  * Checkpointer = state saved after every super-step, keyed by `thread_id`. InMemorySaver (tests) / SqliteSaver (file) /
    Postgres etc. in production. Without a checkpointer there is no memory, no interrupt, no time travel.
  * get_state / get_state_history (newest first) / update_state (writes a NEW checkpoint = a fork).
  * Time travel: `invoke(None, config_with_checkpoint_id)` replays from that checkpoint; nodes before it are NOT re-run.
  * HITL dynamic: `interrupt(payload, response_schema=Model)` inside a node pauses; `Command(resume=value)` continues and
    the node re-runs from its top, `interrupt()` then returns the (validated) resume value.
  * HITL static: `compile(interrupt_before=[...])` / `invoke(..., interrupt_after=[...])`; continue with `invoke(None, cfg)`.
  * durability = "sync" | "async"(default) | "exit": when checkpoints are written (exit = only at the end -> no mid-run resume).

Run:      cd samples && . .venv/bin/activate && python lg/lg05_persistence_hitl.py
Expected: history of 5 checkpoints; replay re-runs only b,c; durability counts sync=5 async=5 exit=1; pause -> "process
          restart" (sqlite re-opened) -> resume -> status 'paid'; static interrupt edited with update_state.
Status:   deterministic, no LLM -> Mock-tested (offline).
"""

import operator
import tempfile
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel

CALLS: list[str] = []  # records which nodes really executed (to prove replay skips earlier ones)


class Chain(TypedDict):
    x: int
    log: Annotated[list[str], operator.add]


def _step(name: str, fn):
    def node(s: Chain) -> dict:
        CALLS.append(name)
        return {"x": fn(s["x"]), "log": [name]}

    return node


def build_chain(saver):
    b = StateGraph(Chain)
    for name, fn in (("a", lambda x: x + 1), ("b", lambda x: x * 10), ("c", lambda x: x - 1)):
        b.add_node(name, _step(name, fn))
    b.add_edge(START, "a").add_edge("a", "b").add_edge("b", "c").add_edge("c", END)
    return b.compile(checkpointer=saver)


class Pay(TypedDict):
    amount: int
    status: str


class Decision(BaseModel):  # shape of the human's answer; resume payload is validated against it
    ok: bool
    note: str = ""


def build_pay(saver, static: bool = False):
    def draft(s: Pay) -> dict:
        return {"status": "drafted"}

    def approve(s: Pay) -> Command[Literal["pay", "reject"]]:
        d = interrupt({"question": f"Pay {s['amount']}?"}, response_schema=Decision)  # pauses here on first run
        return Command(goto="pay" if d.ok else "reject", update={"status": "approved" if d.ok else f"rejected: {d.note}"})

    b = StateGraph(Pay).add_node(draft).add_node("pay", lambda s: {"status": "paid"})
    b.add_node("reject", lambda s: {"status": f"cancelled ({s['status']})"})
    b.add_edge(START, "draft").add_edge("pay", END).add_edge("reject", END)
    if static:  # no approve node: the graph just stops before "pay"
        return b.add_edge("draft", "pay").compile(checkpointer=saver, interrupt_before=["pay"])
    return b.add_node(approve).add_edge("draft", "approve").compile(checkpointer=saver)


def graphs() -> dict:
    return {"lg05_chain": build_chain(None), "lg05_pay_dynamic": build_pay(None), "lg05_pay_static": build_pay(None, True)}


if __name__ == "__main__":
    cfg = {"configurable": {"thread_id": "t1"}}
    g = build_chain(InMemorySaver())
    print("invoke  :", g.invoke({"x": 1, "log": []}, cfg))
    hist = list(g.get_state_history(cfg))  # newest first
    for h in hist:
        print(f"  step {h.metadata['step']:>2} next={h.next} values={h.values}")
    before_b = next(h for h in hist if h.next == ("b",))
    CALLS.clear()
    print("replay  :", g.invoke(None, before_b.config)["x"], "executed:", CALLS)  # a is NOT re-run
    CALLS.clear()
    fork = g.update_state(before_b.config, {"x": 100})  # new checkpoint = fork of history
    print("fork    :", g.invoke(None, fork)["x"], "executed:", CALLS)
    for mode in ("sync", "async", "exit"):
        gm = build_chain(InMemorySaver())
        gm.invoke({"x": 1, "log": []}, {"configurable": {"thread_id": mode}}, durability=mode)
        print(f"durability={mode:5} checkpoints saved: {len(list(gm.get_state_history({'configurable': {'thread_id': mode}})))}")

    with tempfile.TemporaryDirectory() as tmp:
        db, pcfg = str(Path(tmp) / "pay.sqlite"), {"configurable": {"thread_id": "pay-1"}}
        with SqliteSaver.from_conn_string(db) as saver:  # "process 1": run until the human is needed
            gp = build_pay(saver)
            out = gp.invoke({"amount": 500, "status": "new"}, pcfg, version="v2")
            print("paused  :", out.interrupts[0].value, "next =", gp.get_state(pcfg).next)
        with SqliteSaver.from_conn_string(db) as saver:  # "process 2": new saver + new graph object, same file
            gp = build_pay(saver)
            print("reopened:", gp.get_state(pcfg).values, "next =", gp.get_state(pcfg).next)
            print("resumed :", gp.invoke(Command(resume={"ok": True}), pcfg))
            gp.invoke({"amount": 9, "status": "new"}, {"configurable": {"thread_id": "pay-2"}})
            print("rejected:", gp.invoke(Command(resume={"ok": False, "note": "too high"}), {"configurable": {"thread_id": "pay-2"}}))
        with SqliteSaver.from_conn_string(db) as saver:
            gs, scfg = build_pay(saver, static=True), {"configurable": {"thread_id": "pay-3"}}
            gs.invoke({"amount": 70, "status": "new"}, scfg)
            print("static  : stopped before", gs.get_state(scfg).next, "- human edits amount, then continues")
            gs.update_state(scfg, {"amount": 71})
            print("static  :", gs.invoke(None, scfg))
