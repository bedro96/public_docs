"""Thinking models inside a graph: plan with thinking ON, act and format with thinking OFF, keep reasoning out of messages."""
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from pydantic import BaseModel

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_structured_model

PRICES = {"노트북": 1_450_000, "모니터": 320_000, "키보드": 89_000}


@tool
def get_unit_price(item: str) -> int:
    """품목의 단가(원)를 돌려준다. 품목: 노트북, 모니터, 키보드."""
    return PRICES[item]


@tool
def multiply(a: int, b: int) -> int:
    """두 정수를 곱한다."""
    return a * b


class Quote(BaseModel):
    lines: list[str]
    total_krw: int


class State(MessagesState):
    plan: str
    reasoning_log: list[str]  # kept beside the messages, never replayed to the model
    quote: dict


def strip_reasoning(msg: AIMessage) -> AIMessage:
    return msg.model_copy(update={"additional_kwargs": {k: v for k, v in msg.additional_kwargs.items() if k != "reasoning_content"}})


def build_graph(planner, actor, formatter):
    # tool_choice stays "auto": a forced/object tool_choice is rejected by Qwen when thinking is on
    acting = actor.bind_tools([get_unit_price, multiply], tool_choice="auto")

    def plan(state: State) -> dict:
        reply = planner.invoke([SystemMessage("견적 요청을 처리할 단계별 계획을 한국어로 세우세요. 도구: get_unit_price, multiply"), *state["messages"]])
        return {"plan": reply.content, "reasoning_log": [reply.additional_kwargs.get("reasoning_content", "")]}

    def act(state: State) -> dict:
        reply = acting.invoke([SystemMessage(f"다음 계획대로 도구를 호출해 계산하세요.\n계획: {state['plan']}"), *state["messages"]])
        return {"messages": [strip_reasoning(reply)]}

    def format_quote(state: State) -> dict:
        # structured output forces a tool call, so it runs on its own thinking-off model
        quote = formatter.invoke([SystemMessage("대화 내용을 견적 구조로 정리하세요."), *state["messages"]])
        return {"quote": quote.model_dump()}

    g = StateGraph(State)
    g.add_node("plan", plan)
    g.add_node("act", act)
    g.add_node("tools", ToolNode([get_unit_price, multiply]))
    g.add_node("format_quote", format_quote)
    g.add_edge(START, "plan")
    g.add_edge("plan", "act")
    g.add_conditional_edges("act", tools_condition, {"tools": "tools", "__end__": "format_quote"})
    g.add_edge("tools", "act")
    return g.compile()


def demo(planner, actor, formatter) -> None:
    out = build_graph(planner, actor, formatter).invoke({"messages": [("user", "노트북 3대와 모니터 2대 견적을 내 주세요.")]})
    print("plan:", out["plan"])
    print("reasoning stored separately:", [r[:20] for r in out["reasoning_log"]])
    print("reasoning inside messages:", any("reasoning_content" in m.additional_kwargs for m in out["messages"]))
    print("quote:", out["quote"])


def main() -> None:
    try:
        planner = get_chat_model("reasoning", thinking=True, thinking_budget=2048)
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(planner, get_chat_model("cheap"), get_structured_model(Quote, "cheap"))


if __name__ == "__main__":
    main()
