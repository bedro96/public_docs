"""lg04 - A tool-calling (ReAct) agent built by hand, vs the prebuilt `langchain.agents.create_agent`.

Concept: ReAct loop = [llm node] -> if the AI message has tool_calls -> [ToolNode] -> back to [llm]; else END.
  * `ToolNode` runs every tool call of the last AIMessage (in parallel) and appends ToolMessages.
  * `tools_condition` routes "tools" / END by looking for `tool_calls` on the last message.
CURRENT API (langchain 1.5 / langgraph 1.2): `from langchain.agents import create_agent` (nodes: model, tools; middleware hooks).
DEPRECATED: `langgraph.prebuilt.create_react_agent` -> LangGraphDeprecatedSinceV10 warning, removal planned for langgraph 2.0.
Building by hand (below) is still fully supported and is the right choice when you need a custom loop.

Run:      cd samples && . .venv/bin/activate && export FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/
          python lg/lg04_tool_agent_from_scratch.py        (az login = Entra auth; without the env var a scripted fake runs)
Expected: message trace Human -> AI(tool_calls) -> Tool x2 -> AI(final answer), same for create_agent, then the warning text.
Status:   Live-tested with gpt-6-astra (run header prints LIVE/MOCK); offline tests use the scripted fake.
"""

import warnings
from typing import Any

from _fakes import ScriptedChatModel, ai, get_llm
from langchain_core.messages import BaseMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

PROMPT = "You are a terse assistant. Use tools for weather and arithmetic; answer in one sentence."
QUESTION = "What is the weather in Seoul, and what is 17 * 23?"


@tool
def get_weather(city: str) -> str:
    """Current weather for a city (demo data)."""
    return {"Seoul": "14C, clear", "Busan": "17C, windy"}.get(city, "unknown city")


@tool
def multiply(a: int, b: int) -> int:
    """Multiply two integers."""
    return a * b


TOOLS = [get_weather, multiply]


def mock_responder(msgs: list[BaseMessage]):
    """Scripted behaviour: first turn = two parallel tool calls, after the ToolMessages = final answer."""
    tool_out = [m.content for m in msgs if m.type == "tool"]
    if not tool_out:
        return ai("", ("get_weather", {"city": "Seoul"}), ("multiply", {"a": 17, "b": 23}))
    return ai(f"Seoul: {tool_out[0]}; 17 * 23 = {tool_out[1]}.")


def build_agent(llm: Any):
    """The ReAct loop written out explicitly."""
    model = llm.bind_tools(TOOLS)

    def call_llm(state: MessagesState) -> dict:
        return {"messages": [model.invoke([SystemMessage(PROMPT), *state["messages"]])]}

    b = StateGraph(MessagesState)
    b.add_node("llm", call_llm)
    b.add_node("tools", ToolNode(TOOLS))  # handle_tool_errors default: only argument-validation errors become ToolMessages
    b.add_edge(START, "llm")
    b.add_conditional_edges("llm", tools_condition)  # -> "tools" or END
    b.add_edge("tools", "llm")  # the loop
    return b.compile(name="react_by_hand")


def build_prebuilt(llm: Any):
    """Current prebuilt agent: same loop, plus middleware hooks, structured output, context_schema ..."""
    from langchain.agents import create_agent

    return create_agent(llm, TOOLS, system_prompt=PROMPT, name="create_agent")


def trace(messages: list[BaseMessage]) -> None:
    for m in messages:
        calls = [f"{c['name']}({c['args']})" for c in getattr(m, "tool_calls", [])]
        print(f"  {m.type:5} {m.text[:90]!r} {calls or ''}")


def deprecated_demo() -> list[str]:
    """Call the old helper with a fake model and report the warnings LangGraph 1.2.24 really emits."""
    from langgraph.prebuilt import create_react_agent

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        create_react_agent(ScriptedChatModel(responder=mock_responder), TOOLS)
    return [f"{w.category.__name__}: {w.message}" for w in caught]


def graphs() -> dict:
    llm = ScriptedChatModel(responder=mock_responder)
    return {"lg04_react_by_hand": build_agent(llm), "lg04_create_agent": build_prebuilt(llm)}


if __name__ == "__main__":
    llm, label = get_llm(mock_responder)
    print("run mode:", label)
    for name, graph in (("by hand", build_agent(llm)), ("create_agent", build_prebuilt(llm))):
        out = graph.invoke({"messages": [("user", QUESTION)]})
        print(f"[{name}] nodes={list(graph.get_graph().nodes)}")
        trace(out["messages"])
    print("deprecated create_react_agent ->", deprecated_demo())
