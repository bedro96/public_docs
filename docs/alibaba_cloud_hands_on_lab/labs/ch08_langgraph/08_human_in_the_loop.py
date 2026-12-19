"""Human-in-the-loop: interrupt() before a risky tool, resume with approve / edit / reject, and the no-checkpointer failure."""
from langchain_core.messages import SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command, interrupt

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model


@tool
def lookup_order(order_id: str) -> str:
    """주문 상태를 조회한다 (읽기 전용)."""
    return f"{order_id}: 배송 완료, 결제 금액 52,000원"


@tool
def issue_refund(order_id: str, amount: int) -> str:
    """주문을 환불한다 (되돌릴 수 없음)."""
    return f"{order_id} 에 {amount:,}원을 환불했습니다."


TOOLS = {t.name: t for t in (lookup_order, issue_refund)}
RISKY = {"issue_refund"}


def build_graph(llm, checkpointer):
    model = llm.bind_tools(list(TOOLS.values()))

    def call_model(state: MessagesState) -> dict:
        return {"messages": [model.invoke([SystemMessage("고객센터 상담원입니다. 한국어 존댓말로 답하세요."), *state["messages"]])]}

    def act(state: MessagesState) -> dict:
        calls = state["messages"][-1].tool_calls
        # Ask for every risky call BEFORE running anything. On resume this node restarts from the top and each
        # interrupt() returns the stored answer in order, so no tool has run twice by the time we reach the loop below.
        decisions = {c["id"]: interrupt({"tool": c["name"], "args": c["args"]}) for c in calls if c["name"] in RISKY}
        out = []
        for c in calls:
            d = decisions.get(c["id"], {"type": "approve"})
            if d["type"] == "reject":
                out.append(ToolMessage("사용자가 실행을 거절했습니다.", tool_call_id=c["id"], name=c["name"], status="error"))
            else:
                result = TOOLS[c["name"]].invoke(d.get("args", c["args"]))  # an "edit" decision replaces the arguments
                out.append(ToolMessage(str(result), tool_call_id=c["id"], name=c["name"]))
        return {"messages": out}

    def route(state: MessagesState) -> str:
        return "act" if state["messages"][-1].tool_calls else END

    g = StateGraph(MessagesState)
    g.add_node("model", call_model)
    g.add_node("act", act)
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, ["act", END])
    g.add_edge("act", "model")
    return g.compile(checkpointer=checkpointer)


def demo(llm) -> None:
    cfg = {"configurable": {"thread_id": "refund-1"}}
    app = build_graph(llm, InMemorySaver())
    first = app.invoke({"messages": [("user", "A-1001 주문을 5만 원 환불해 주세요.")]}, cfg)
    print("paused:", first["__interrupt__"][0].value)
    done = app.invoke(Command(resume={"type": "edit", "args": {"order_id": "A-1001", "amount": 30000}}), cfg)
    print("answer:", done["messages"][-1].content)

    stateless = build_graph(llm, None)
    stateless.invoke({"messages": [("user", "A-1001 주문을 환불해 주세요.")]}, {"configurable": {"thread_id": "x"}})
    try:
        stateless.invoke(Command(resume={"type": "approve"}), {"configurable": {"thread_id": "x"}})
    except RuntimeError as exc:
        print("without checkpointer:", exc)


def main() -> None:
    try:
        llm = get_chat_model("chat")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(llm)


if __name__ == "__main__":
    main()
