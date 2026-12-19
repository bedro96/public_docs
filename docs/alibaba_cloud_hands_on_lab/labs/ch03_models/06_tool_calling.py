"""Tool calling by hand: bind_tools -> read tool_calls -> run them -> send ToolMessages back -> final answer."""
from __future__ import annotations

from typing import Annotated

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import BaseTool, tool

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

SYSTEM = "당신은 여행 도우미입니다. 필요하면 도구를 호출하고, 최종 답변은 존댓말로 작성합니다."
WEATHER = {"서울": "맑음, 12도", "부산": "흐림, 15도", "제주": "비, 14도"}  # fictional data
KRW_PER_USD = 1400  # fictional fixed rate


@tool
def get_weather(city: Annotated[str, "도시 이름 (예: 서울)"]) -> str:
    """도시의 현재 날씨를 알려 줍니다."""
    if city not in WEATHER:
        raise ValueError(f"지원하지 않는 도시입니다: {city}")
    return WEATHER[city]


@tool
def krw_to_usd(amount_krw: Annotated[float, "원화 금액"]) -> str:
    """원화 금액을 미국 달러로 환산합니다."""
    return f"{amount_krw / KRW_PER_USD:.2f} USD"


TOOLS: list[BaseTool] = [get_weather, krw_to_usd]


def run_tool_calls(ai: AIMessage, tools: list[BaseTool]) -> list[ToolMessage]:
    """Every tool_call needs exactly one ToolMessage with the same id, in the same turn, or the next request is a 400."""
    registry = {t.name: t for t in tools}  # allow-list: a name the model invents is never executed
    out: list[ToolMessage] = []
    for call in ai.tool_calls:
        if call["name"] not in registry:
            out.append(ToolMessage(content=f"알 수 없는 도구: {call['name']}", tool_call_id=call["id"], status="error"))
            continue
        try:
            out.append(registry[call["name"]].invoke(call))  # a full tool_call dict in -> a ToolMessage out
        except Exception as exc:  # let the model see the error and repair its arguments
            out.append(ToolMessage(content=f"도구 오류: {exc}", tool_call_id=call["id"], status="error"))
    out += [
        ToolMessage(content="인자가 올바른 JSON 이 아닙니다. 다시 호출하세요.", tool_call_id=bad["id"], status="error")
        for bad in ai.invalid_tool_calls
    ]
    return out


def run_tool_loop(llm, tools: list[BaseTool], question: str, *, first_choice: str | None = None, max_steps: int = 5):
    """Returns (answer, messages). `first_choice` forces a tool on the first step only; forcing it every step never ends."""
    if first_choice and llm.enable_thinking:  # the server rejects a forced/named tool_choice in thinking mode (R2)
        raise ValueError("사고 모드에서는 tool_choice 를 강제할 수 없습니다. thinking=False 모델을 쓰세요.")
    messages: list[BaseMessage] = [SystemMessage(SYSTEM), HumanMessage(question)]
    bound = llm.bind_tools(tools, tool_choice=first_choice or "auto")
    for _ in range(max_steps):
        ai = bound.invoke(messages)
        messages.append(ai)
        if not ai.tool_calls and not ai.invalid_tool_calls:
            return ai.content, messages
        messages += run_tool_calls(ai, tools)
        bound = llm.bind_tools(tools, tool_choice="auto")
    raise RuntimeError(f"{max_steps}단계 안에 끝나지 않았습니다.")


def main() -> None:
    try:
        llm = get_chat_model("chat", thinking=False, temperature=0.0)
    except MissingApiKeyError as e:
        print(e)
        return
    answer, messages = run_tool_loop(llm, TOOLS, "서울 날씨를 알려 주고, 여행 경비 15만원이 몇 달러인지도 알려 주세요.")
    for m in messages:
        print(f"{m.type:>5}: {m.content or [(c['name'], c['args']) for c in getattr(m, 'tool_calls', [])]}")
    print("최종 답변:", answer)


if __name__ == "__main__":
    main()
