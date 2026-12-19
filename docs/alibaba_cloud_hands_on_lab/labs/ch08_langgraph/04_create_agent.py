"""The same agent with langchain.agents.create_agent: fewer lines, and middleware instead of hand-written nodes."""
from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, wrap_tool_call
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool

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


@wrap_tool_call
def tool_errors_as_messages(request, handler):
    # create_agent lets a tool exception escape invoke(); turn it into a ToolMessage so the model can recover
    try:
        return handler(request)
    except Exception as exc:
        return ToolMessage(f"도구 오류({type(exc).__name__}): {exc}", tool_call_id=request.tool_call["id"], status="error")


def build_agent(llm, max_model_calls: int = 6):
    return create_agent(
        llm,
        tools=[get_temperature, add],
        system_prompt=SYSTEM,
        middleware=[tool_errors_as_messages, ModelCallLimitMiddleware(run_limit=max_model_calls, exit_behavior="end")],
        name="weather_agent",
    )


def demo(llm) -> None:
    agent = build_agent(llm)
    print("nodes:", [n for n in agent.get_graph().nodes if not n.startswith("__")])
    result = agent.invoke({"messages": [("user", "서울과 부산의 기온을 알려 주고 두 기온의 합도 계산해 주세요.")]})
    print("types:", [m.type for m in result["messages"]])
    print("answer:", result["messages"][-1].content)


def main() -> None:
    try:
        llm = get_chat_model("chat")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(llm)


if __name__ == "__main__":
    main()
