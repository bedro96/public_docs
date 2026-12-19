"""lc04 - Tools + agents with LangChain v1: @tool, ToolRuntime/context, create_agent, errors, streaming (GPT-6 Astra).

Purpose : a 3-tool agent (weather stub, calculator, KB lookup) showing parallel tool calls, runtime context injection,
          the 3 ways tool errors surface, the 2 stream modes, and why langgraph.prebuilt.create_react_agent is legacy.
Run     : cd samples && . .venv/bin/activate && az login
          export FOUNDRY_OPENAI_BASE_URL=https://<res>.openai.azure.com/openai/v1/
          python lc/lc04_tools_agent.py
Expected: A) 4 tool calls in ONE AIMessage + answer  B) ToolException / propagate / ToolErrorMiddleware
          C) updates + token stream  D) deprecation warning of create_react_agent.
Status  : Live-tested (Entra ID, eus2, 2026-11-25).  Offline fake-model tests: tests/lc/test_lc_offline.py.
"""

import ast
import operator
import sys
import warnings
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import astra  # noqa: E402

from langchain.agents import create_agent  # noqa: E402
from langchain.agents.middleware import ToolErrorMiddleware  # noqa: E402
from langchain.tools import ToolException, ToolRuntime, tool  # noqa: E402

WEATHER = {"Seoul": 21, "Busan": 24, "Tokyo": 19}  # stub data (deg C)
KB = {"refund": "Refunds are issued within 5 business days.", "shipping": "Standard shipping takes 3-5 days."}
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


class Ctx(BaseModel):  # run-scoped, read-only data: passed as context=..., never shown to the model
    user: str = "guest"
    units: Literal["C", "F"] = "C"


class WeatherArgs(BaseModel):
    city: str = Field(description="City name, e.g. Seoul")


@tool(args_schema=WeatherArgs)
def get_weather(city: str, runtime: ToolRuntime[Ctx]) -> str:
    """Current temperature in a city (stub data)."""
    temp = WEATHER.get(city.strip().title())
    if temp is None:
        raise ToolException(f"No data for '{city}'. Known cities: {', '.join(WEATHER)}")
    shown = temp if runtime.context.units == "C" else round(temp * 9 / 5 + 32)
    return f"{city.title()}: {shown} {runtime.context.units} (asked by {runtime.context.user})"


@tool
def calculator(expression: str) -> float:
    """Evaluate an arithmetic expression such as '12*(3+4)'. Supports + - * / and parentheses."""
    def ev(n: ast.AST) -> float:  # AST walk instead of eval(): no code execution
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in OPS:
            return OPS[type(n.op)](ev(n.left), ev(n.right))
        raise ValueError(f"unsupported expression: {expression!r}")
    return ev(ast.parse(expression, mode="eval").body)


@tool
def kb_lookup(topic: Literal["refund", "shipping"]) -> str:
    """Look up a support policy in the knowledge base."""
    return KB[topic]


get_weather.handle_tool_error = True  # @tool() has no such kwarg: set the BaseTool field; ToolException text -> ToolMessage
TOOLS = [get_weather, calculator, kb_lookup]


def on_error(exc: Exception, request) -> str | None:  # opt-in: return text -> ToolMessage(status="error"); None -> propagate
    return f"{type(exc).__name__}: {exc}" if isinstance(exc, (ZeroDivisionError, ValueError)) else None


def build_agent(model, **kw):
    return create_agent(model, tools=TOOLS, context_schema=Ctx, system_prompt="Use tools; answer in one short line.", **kw)


def main() -> None:
    llm, ctx = astra(reasoning={"effort": "low"}), Ctx(user="dana", units="F")
    agent = build_agent(llm)

    print("== A) parallel tool calls + runtime context")
    q = "Weather in Seoul and Busan, 12*(3+4), and the refund policy?"
    out = agent.invoke({"messages": q}, context=ctx)
    for m in out["messages"]:
        calls = [f"{c['name']}({c['args']})" for c in getattr(m, "tool_calls", [])]
        print(f"  {type(m).__name__:<12}", calls or m.text[:90])

    print("\n== B) tool errors")
    print("  ToolException (handle_tool_error=True):", agent.invoke({"messages": "Weather in Atlantis?"}, context=ctx)["messages"][-1].text[:80])
    try:
        agent.invoke({"messages": "Compute 1/0 with the calculator"})
    except ZeroDivisionError as e:  # ToolNode only converts *argument validation* errors by default
        print("  plain exception propagates ->", type(e).__name__)
    safe = build_agent(llm, middleware=[ToolErrorMiddleware(on_error)])
    out = safe.invoke({"messages": "Compute 1/0 with the calculator"})
    print("  ToolErrorMiddleware ->", [(m.status, m.content[:40]) for m in out["messages"] if m.type == "tool"])

    print("\n== C) agent.stream(stream_mode=['updates','messages'])")
    tokens, nodes = 0, []
    for mode, data in agent.stream({"messages": q}, context=ctx, stream_mode=["updates", "messages"]):
        if mode == "messages":  # (AIMessageChunk, metadata): token-level
            tokens += 1
        else:  # {node_name: state_update}: one entry per finished node
            nodes.append(next(iter(data)))
    print(f"  message chunks={tokens}  node updates={nodes}")

    print("\n== D) legacy API")
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        from langgraph.prebuilt import create_react_agent  # noqa: PLC0415

        create_react_agent(llm, TOOLS)
    print("  create_react_agent ->", w[0].category.__name__, "|", str(w[0].message)[:100])


if __name__ == "__main__":
    main()
