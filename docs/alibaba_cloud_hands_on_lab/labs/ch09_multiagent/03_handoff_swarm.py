"""Handoff / swarm: agents hand the conversation to each other with tools that return Command(goto=..., graph=Command.PARENT)."""
from typing import Literal

from langchain.agents import create_agent
from langchain.tools import ToolRuntime
from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

AGENTS = {
    "triage": "접수 담당입니다. 문의를 듣고 결제·환불이면 billing, 오류·장애이면 tech 담당에게 넘깁니다.",
    "billing": "결제·환불 담당입니다. 환불은 영업일 기준 3일 이내 처리라고 안내합니다. 기술 문의면 tech 에게 넘깁니다.",
    "tech": "기술 지원 담당입니다. 로그인·장애 문의에 단계별로 답합니다. 결제 문의면 billing 에게 넘깁니다.",
}


class SwarmState(MessagesState):
    active: str  # who answers the next user turn: this is what makes it a swarm, not a supervisor tree


def make_handoff(target: str, keep_tool_call: bool = True):
    @tool(f"transfer_to_{target}", description=f"{target} 담당에게 대화를 넘긴다. 직접 답할 수 없는 문의일 때만 사용한다.")
    def handoff(runtime: ToolRuntime) -> Command:
        reply = ToolMessage(f"{target} 담당에게 넘겼습니다.", tool_call_id=runtime.tool_call_id, name=f"transfer_to_{target}")
        update: list = [reply]
        if keep_tool_call:
            # Command.PARENT replaces what the parent sees of this turn. Without the AIMessage that asked for the tool,
            # the parent history holds a ToolMessage with no matching tool_call and the next model call is rejected.
            update.insert(0, next(m for m in reversed(runtime.state["messages"]) if isinstance(m, AIMessage)))
        return Command(goto=target, graph=Command.PARENT, update={"messages": update, "active": target})

    return handoff


def find_orphans(messages) -> list[str]:
    """ids of ToolMessages whose tool_call does not appear in any earlier AIMessage"""
    asked, orphans = set(), []
    for m in messages:
        if isinstance(m, AIMessage):
            asked |= {c["id"] for c in m.tool_calls}
        elif isinstance(m, ToolMessage) and m.tool_call_id not in asked:
            orphans.append(m.tool_call_id)
    return orphans


def build_swarm(models: dict, checkpointer=None, keep_tool_call: bool = True):
    g = StateGraph(SwarmState)
    for name, prompt in AGENTS.items():
        others = [t for t in AGENTS if t != name]
        agent = create_agent(models[name], tools=[make_handoff(t, keep_tool_call) for t in others], system_prompt=prompt, name=name)
        g.add_node(name, agent, destinations=tuple(others))
        g.add_edge(name, END)  # an agent that answers without a handoff ends the turn
    g.add_conditional_edges(START, lambda s: s.get("active") or "triage", list(AGENTS))
    return g.compile(checkpointer=checkpointer)


def demo(models: dict) -> None:
    cfg = {"configurable": {"thread_id": "swarm-1"}}
    app = build_swarm(models, InMemorySaver())
    for question in ("지난주 결제를 환불받고 싶어요.", "환불은 며칠 걸리나요?"):
        out = app.invoke({"messages": [("user", question)]}, cfg)
        print(f"Q: {question}\nA({out['active']}): {out['messages'][-1].content}")
    print("orphan tool messages:", find_orphans(out["messages"]))


def main() -> None:
    try:
        llm = get_chat_model("cheap")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo({name: llm for name in AGENTS})


if __name__ == "__main__":
    main()
