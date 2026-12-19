"""lg07 - Subgraphs, supervisor multi-agent, and handoffs (Command(graph=Command.PARENT)).

Concepts
  * Subgraph = compiled graph used as a node. Same state keys -> add it directly; different schema -> wrapper node maps state.
  * Supervisor: a routing LLM picks the next worker (`Command(goto=worker)`), workers report back, supervisor says FINISH.
    The routing call is `with_structured_output(Route)` - the spot where a Microsoft-Decision-1 `Choice` can replace the LLM.
  * Handoff: a tool returns `Command(goto="support", graph=Command.PARENT, update=...)`; the agent (a subgraph) passes control
    to a SIBLING node of the parent. Forward the messages + a ToolMessage so the history stays valid.

Run:      cd samples && . .venv/bin/activate && [export FOUNDRY_OPENAI_BASE_URL=...] python lg/lg07_subgraphs_multiagent.py
Expected: subgraph result; supervisor trail researcher -> mathematician -> FINISH; handoff path sales -> support.
Status:   Live-tested with gpt-6-astra when FOUNDRY_OPENAI_BASE_URL is set; offline tests use a scripted model (Mock).
"""

import json
import operator
from typing import Annotated, Any, Literal, TypedDict

from _fakes import ScriptedChatModel, ai, get_llm
from langchain.agents import create_agent
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage, ToolMessage
from langchain_core.tools import InjectedToolCallId, tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import InjectedState
from langgraph.types import Command
from pydantic import BaseModel


# ---- A. subgraphs: shared schema vs different schema ------------------------------------------
class Parent(TypedDict):
    question: str
    answer: str


class Inner(TypedDict):  # different keys than Parent
    query: str
    hits: list[str]


def build_subgraphs():
    """START -> shared (subgraph with the Parent schema, added directly) -> mapped (subgraph with the Inner schema via wrapper)."""
    shared = StateGraph(Parent).add_node("up", lambda s: {"answer": s["question"].upper()}).add_edge(START, "up").compile()
    inner = StateGraph(Inner).add_node("find", lambda s: {"hits": [f"hit:{s['query']}"] * 2}).add_edge(START, "find").compile()

    def mapped(s: Parent) -> dict:  # wrapper: parent -> inner input, inner output -> parent
        return {"answer": ",".join(inner.invoke({"query": s["answer"], "hits": []})["hits"])}

    b = StateGraph(Parent).add_node("shared", shared).add_node("mapped", mapped)
    return b.add_edge(START, "shared").add_edge("shared", "mapped").compile()


# ---- B. supervisor ------------------------------------------------------------------------------
class Route(BaseModel):
    next: Literal["researcher", "mathematician", "FINISH"]
    reason: str


class Sup(MessagesState):
    trail: Annotated[list[str], operator.add]


@tool
def lookup(topic: str) -> str:
    """Look up a fact (demo data)."""
    return "Seoul is the capital of South Korea." if "seoul" in topic.lower() or "korea" in topic.lower() else "no data"


@tool
def multiply(a: int, b: int) -> int:
    """Multiply two integers."""
    return a * b


SUP = ("You supervise 'researcher' (facts, no maths) and 'mathematician' (multiplication only). Messages tagged [name] are their "
       "reports. Pick a worker that has NOT reported yet and is needed, or FINISH once every part of the request is answered.")


def build_supervisor(llm: Any):
    router = llm.with_structured_output(Route)
    agents = {"researcher": create_agent(llm, [lookup], system_prompt="You are a researcher. Answer ONLY the factual part, via lookup. One sentence."),
              "mathematician": create_agent(llm, [multiply], system_prompt="You are a mathematician. Answer ONLY the arithmetic, via multiply. One sentence.")}

    def supervisor(s: Sup) -> Command[Literal["researcher", "mathematician", "__end__"]]:
        r = router.invoke([SystemMessage(SUP), *s["messages"]])
        nxt = "FINISH" if r.next in s.get("trail", []) else r.next  # loop guard: each worker runs at most once
        return Command(goto=END if nxt == "FINISH" else nxt, update={"trail": [nxt]})

    def worker(name: str):
        def node(s: Sup) -> Command[Literal["supervisor"]]:
            out = agents[name].invoke({"messages": s["messages"]})
            # put the worker name in the CONTENT: AIMessage.name is dropped by the Responses API, so the router could not see it
            return Command(goto="supervisor", update={"messages": [AIMessage(f"[{name}] {out['messages'][-1].text}", name=name)]})

        return node

    b = StateGraph(Sup).add_node(supervisor).add_node("researcher", worker("researcher")).add_node("mathematician", worker("mathematician"))
    return b.add_edge(START, "supervisor").compile()


# ---- C. handoff between sibling agents ----------------------------------------------------------
def handoff(to: str):
    @tool(f"transfer_to_{to}")
    def transfer(state: Annotated[dict, InjectedState], tool_call_id: Annotated[str, InjectedToolCallId]) -> Command:
        """Transfer the conversation to the other specialist."""
        done = ToolMessage(f"Transferred to {to}", tool_call_id=tool_call_id)
        return Command(goto=to, graph=Command.PARENT, update={"messages": [*state["messages"], done]})

    return transfer


def build_handoff(llm: Any):
    sales = create_agent(llm, [handoff("support")], system_prompt="You are SALES. Answer pricing. For refunds or technical problems call transfer_to_support.")
    support = create_agent(llm, [handoff("sales")], system_prompt="You are SUPPORT. Fix problems and process refunds. One sentence.")
    b = StateGraph(MessagesState).add_node("sales", sales, destinations=("support",)).add_node("support", support, destinations=("sales",))
    return b.add_edge(START, "sales").compile()  # destinations= only affects the diagram


def mock_responder(msgs: list[BaseMessage]) -> AIMessage:
    sys_ = msgs[0].text if msgs and msgs[0].type == "system" else ""
    spoken = {m.name for m in msgs if m.type == "ai" and m.name}
    tools = [m.content for m in msgs if m.type == "tool"]
    if sys_.startswith("You supervise"):
        nxt = next((n for n in ("researcher", "mathematician") if n not in spoken), "FINISH")
        return ai(json.dumps({"next": nxt, "reason": "scripted"}))
    if "researcher" in sys_ or "mathematician" in sys_:
        call = ("lookup", {"topic": "Seoul"}) if "researcher" in sys_ else ("multiply", {"a": 12, "b": 12})
        return ai(f"Result: {tools[-1]}") if tools else ai("", call)
    if "SALES" in sys_ and not tools:
        return ai("", ("transfer_to_support", {}))
    return ai("SUPPORT: I can process your refund.")


def graphs() -> dict:
    llm = ScriptedChatModel(responder=mock_responder)
    return {"lg07_subgraphs": build_subgraphs(), "lg07_supervisor": build_supervisor(llm), "lg07_handoff": build_handoff(llm)}


if __name__ == "__main__":
    llm, label = get_llm(mock_responder)
    print("run mode:", label)
    print("subgraphs         :", build_subgraphs().invoke({"question": "hi", "answer": ""}))
    out = build_supervisor(llm).invoke({"messages": [("user", "What is the capital of South Korea (use lookup), and what is 12*12?")]}, {"recursion_limit": 15})
    print("supervisor trail  :", out["trail"])
    print("worker answers    :", [(m.name, m.text) for m in out["messages"] if m.type == "ai" and m.name])
    g = build_handoff(llm)
    path = [n for u in g.stream({"messages": [("user", "My router is broken, I want a refund")]}, stream_mode="updates") for n in u]
    print("handoff path      :", path)
