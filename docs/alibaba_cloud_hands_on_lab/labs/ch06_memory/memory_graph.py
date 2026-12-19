"""Chapter 06 shared graph: recall -> answer -> extract, with a checkpointer (this thread) and a store (all threads)."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from langchain_core.messages import SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.runtime import Runtime

from memory_core import MEMORY_RULES, extract_facts, memory_block, recall, upsert_fact

log = logging.getLogger("memory")
PERSONA = "당신은 개인 비서 '단비'입니다. 합니다체로 3문장 이내로 답합니다."


@dataclass
class Ctx:
    user_id: str  # comes from the logged-in session on the server, never from the model or the message text


def build_graph(llm, extractor=None, *, store, checkpointer=None, recall_limit: int = 3, max_age_days: float | None = 180):
    """`extractor` None = no automatic extraction (memories are then written by tools or by hand)."""

    def answer(state: MessagesState, runtime: Runtime[Ctx]) -> dict:
        found = recall(runtime.store, runtime.context.user_id, state["messages"][-1].text,
                       limit=recall_limit, max_age_days=max_age_days)
        block = memory_block(found)
        system = PERSONA + (f"\n\n{MEMORY_RULES}\n{block}" if block else "")
        return {"messages": [llm.invoke([SystemMessage(system), *state["messages"]])]}

    def extract(state: MessagesState, runtime: Runtime[Ctx]) -> dict:
        try:  # a failed extraction must never break the answer the user already got
            for fact in extract_facts(extractor, state["messages"][-2:]):
                upsert_fact(runtime.store, runtime.context.user_id, fact)
        except Exception as exc:
            log.warning("memory extraction failed: %s", type(exc).__name__)
        return {}

    g = StateGraph(MessagesState, context_schema=Ctx)
    g.add_node("answer", answer)
    g.add_edge(START, "answer")
    if extractor is None:
        g.add_edge("answer", END)
    else:
        g.add_node("extract", extract)
        g.add_edge("answer", "extract")
        g.add_edge("extract", END)
    return g.compile(checkpointer=checkpointer, store=store)


def say(graph, user_id: str, thread_id: str, text: str) -> str:
    out = graph.invoke({"messages": [("user", text)]}, {"configurable": {"thread_id": thread_id}}, context=Ctx(user_id))
    return out["messages"][-1].text
