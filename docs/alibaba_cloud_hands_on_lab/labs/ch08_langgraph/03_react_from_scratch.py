"""A ReAct agent built from scratch: model node (bind_tools) -> ToolNode -> back, with tool errors and a step guard."""
from langchain_core.messages import AIMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

SYSTEM = "당신은 날씨 도우미입니다. 도구로 확인한 값만 사용하고, 한국어 존댓말로 짧게 답하세요."
WEATHER = {"서울": 3, "부산": 8, "제주": 11}


@tool
def get_temperature(city: str) -> str:
    """도시의 현재 기온(섭씨)을 알려 준다. 지원 도시: 서울, 부산, 제주."""
    if city not in WEATHER:
        raise ValueError(f"지원하지 않는 도시입니다: {city}")
    return f"{city} 현재 기온은 {WEATHER[city]}도입니다."


@tool
def add(a: float, b: float) -> float:
    """두 수를 더한다."""
    return a + b


class AgentState(MessagesState):
    steps: int  # number of model calls so far: the guard against endless tool loops


def build_agent(llm, tools=(get_temperature, add), max_steps: int = 6):
    model = llm.bind_tools(list(tools))

    def call_model(state: AgentState) -> dict:
        reply = model.invoke([SystemMessage(SYSTEM), *state["messages"]])
        return {"messages": [reply], "steps": state.get("steps", 0) + 1}

    def route(state: AgentState) -> str:
        if tools_condition(state) == END:
            return END
        return "tools" if state["steps"] < max_steps else "give_up"

    def give_up(state: AgentState) -> dict:
        # every pending tool_call needs a ToolMessage, or the next request is rejected by the API
        pending = [
            ToolMessage("단계 한도를 넘겨 실행하지 않았습니다.", tool_call_id=c["id"], name=c["name"], status="error")
            for c in state["messages"][-1].tool_calls
        ]
        return {"messages": [*pending, AIMessage("단계 한도에 도달해 여기서 멈춥니다. 질문을 더 작게 나눠 주세요.")]}

    g = StateGraph(AgentState)
    g.add_node("model", call_model)
    g.add_node("tools", ToolNode(list(tools), handle_tool_errors=lambda e: f"도구 오류({type(e).__name__}): {e}"))
    g.add_node("give_up", give_up)
    g.add_edge(START, "model")
    g.add_conditional_edges("model", route, ["tools", "give_up", END])
    g.add_edge("tools", "model")
    g.add_edge("give_up", END)
    return g.compile()


def describe(msg) -> str:
    if isinstance(msg, ToolMessage):
        return f"tool[{msg.status}] {msg.content}"
    calls = getattr(msg, "tool_calls", None)
    body = ", ".join(f"{c['name']}({c['args']})" for c in calls) if calls else msg.content
    return f"{msg.type}: {body}"


def demo(llm) -> None:
    result = build_agent(llm).invoke({"messages": [("user", "서울과 부산의 기온을 알려 주고 두 기온의 합도 계산해 주세요.")]})
    for m in result["messages"]:
        print(describe(m))
    print("model calls:", result["steps"])


def main() -> None:
    try:
        llm = get_chat_model("chat")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(llm)


if __name__ == "__main__":
    main()
