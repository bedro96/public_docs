"""lc08 - create_agent middleware, streaming modes and MCP (LangChain 1.5.2, langchain-mcp-adapters 0.3.2).

Run:     cd samples && . .venv/bin/activate && python lc/lc08_middleware_mcp_streaming.py
Status:  Live-tested on gpt-6-astra (every section). Offline checks: tests/lc/test_lc_tools_offline.py.
Expected output: shipped-middleware list; HITL interrupt then an *edited* refund (5000 -> 3000);
  tool-call limit blocks extra calls; fallback answers although the primary deployment is bogus;
  email/card redacted before the model sees them; dynamic prompt changes tone; per-mode chunk counts;
  MCP tools (add, order_status) called through a local stdio server (lc/mcp_demo_server.py).
"""

import asyncio
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make samples/common.py importable

from common import astra  # noqa: E402
from langchain.agents import create_agent  # noqa: E402
from langchain.agents import middleware as mw  # noqa: E402
from langchain.tools import ToolRuntime, tool  # noqa: E402
from langgraph.checkpoint.memory import InMemorySaver  # noqa: E402
from langgraph.types import Command  # noqa: E402

SERVER = Path(__file__).with_name("mcp_demo_server.py")


@tool
def refund(order_id: str, amount: int) -> str:
    """Refund an order (KRW)."""
    return f"refunded {amount} KRW for {order_id}"


@tool
def slow_lookup(q: str, runtime: ToolRuntime) -> str:
    """Look something up (emits progress events)."""
    runtime.stream_writer({"progress": "searching..."})  # shows up in stream_mode="custom"
    return f"result for {q}"


@dataclass
class Ctx:  # per-call runtime context (not stored in messages)
    tone: str = "formal"


@mw.dynamic_prompt  # system prompt computed per model call
def tone_prompt(request: mw.ModelRequest) -> str:
    return f"Answer in a {request.runtime.context.tone} tone, max 15 words."


CALLS: list[int] = []


@mw.before_model  # hook before every model call; return None = no state change
def count_calls(state, runtime) -> None:
    CALLS.append(len(state["messages"]))


@mw.wrap_model_call  # wraps the call itself: retry, fallback, edit request/response
def tag_response(request: mw.ModelRequest, handler):
    response = handler(request)
    response.result[0].additional_kwargs["tagged"] = True
    return response


def shipped_middleware() -> list[str]:
    return sorted(n for n in dir(mw) if n.endswith("Middleware"))


def hitl_demo(model) -> tuple[dict, str]:
    """Pause before `refund`; a human edits the amount and resumes with Command(resume=...)."""
    cfg = {"configurable": {"thread_id": "hitl"}}
    hitl = mw.HumanInTheLoopMiddleware(interrupt_on={"refund": {"allowed_decisions": ["approve", "edit", "reject"]}})
    agent = create_agent(model, tools=[refund], checkpointer=InMemorySaver(), middleware=[hitl])
    paused = agent.invoke({"messages": [("user", "Refund 5000 KRW for order A-1002.")]}, cfg)
    request = paused["__interrupt__"][0].value["action_requests"][0]
    edited = {"name": "refund", "args": {**request["args"], "amount": 3000}}
    done = agent.invoke(Command(resume={"decisions": [{"type": "edit", "edited_action": edited}]}), cfg)
    return request, done["messages"][-1].text


def limits_demo(model) -> list[str]:
    limits = [mw.ToolCallLimitMiddleware(run_limit=1), mw.ModelCallLimitMiddleware(run_limit=3)]
    agent = create_agent(model, tools=[slow_lookup], middleware=limits)
    out = agent.invoke({"messages": [("user", "Call slow_lookup separately for a, b and c, then answer.")]})
    return [m.text[:45] for m in out["messages"] if m.type == "tool"]


def fallback_demo(model) -> str:
    bad = astra(model="no-such-deployment", max_retries=0)  # 404 -> next model in the chain
    return create_agent(bad, tools=[], middleware=[mw.ModelFallbackMiddleware(model)]).invoke(
        {"messages": [("user", "Say OK")]})["messages"][-1].text


def pii_demo(model) -> str:
    guards = [mw.PIIMiddleware("email", strategy="redact"), mw.PIIMiddleware("credit_card", strategy="mask")]
    out = create_agent(model, tools=[], middleware=guards).invoke(
        {"messages": [("user", "Mail minji@contoso.com, card 4111 1111 1111 1111")]})
    return out["messages"][0].text  # what the model (and the checkpoint) actually saw


def custom_demo(model) -> tuple[str, bool, list[int]]:
    agent = create_agent(model, tools=[], middleware=[tone_prompt, count_calls, tag_response], context_schema=Ctx)
    msg = agent.invoke({"messages": [("user", "Say hi")]}, context=Ctx(tone="pirate"))["messages"][-1]
    return msg.text, msg.additional_kwargs.get("tagged", False), CALLS


def stream_demo(model) -> dict[str, int]:
    """Count chunks per mode: messages=tokens, updates=per-node deltas, custom=writer events, values=full state."""
    agent = create_agent(model, tools=[slow_lookup])
    counts: dict[str, int] = {}
    for mode, _chunk in agent.stream({"messages": [("user", "Use slow_lookup for 'x', then reply in 5 words")]},
                                     stream_mode=["messages", "updates", "custom", "values"]):
        counts[mode] = counts.get(mode, 0) + 1
    return counts


async def mcp_demo(model) -> str:
    from langchain_mcp_adapters.client import MultiServerMCPClient  # pip install langchain-mcp-adapters

    client = MultiServerMCPClient({"demo": {"transport": "stdio", "command": sys.executable, "args": [str(SERVER)]}})
    tools = await client.get_tools()  # MCP tools -> ordinary LangChain tools
    agent = create_agent(model, tools=tools)
    out = await agent.ainvoke({"messages": [("user", "Status of order A-1001, and what is 17+25?")]})
    return f"{[t.name for t in tools]} -> {out['messages'][-1].text}"


def main() -> None:
    model = astra()
    print("[0] shipped:", ", ".join(shipped_middleware()))
    request, answer = hitl_demo(model)
    print(f"[1] HITL asked for {request['args']} -> {answer}")
    print("[2] tool results under run_limit=1:", limits_demo(model))
    print("[3] fallback:", fallback_demo(model))
    print("[4] PII:", pii_demo(model))
    print("[5] dynamic prompt / wrap_model_call / before_model:", custom_demo(model))
    print("[6] stream chunks per mode:", stream_demo(model))
    print("[7] MCP:", asyncio.run(mcp_demo(model)))


if __name__ == "__main__":
    main()
