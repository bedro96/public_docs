"""Agent middleware: tool-error recovery, call limits, per-request prompt, summarization and human approval."""
from __future__ import annotations

from langchain.agents import create_agent
from langchain.agents.middleware import (
    HumanInTheLoopMiddleware, ModelCallLimitMiddleware, SummarizationMiddleware, ToolCallLimitMiddleware,
    dynamic_prompt, wrap_tool_call,
)
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

SYSTEM = "당신은 '한빛전자' 고객센터 상담원입니다. 존댓말(합니다체)로 답합니다."
SUMMARY_PROMPT = (  # the built-in template is English; a Korean one keeps names and numbers intact
    "다음 대화에서 이후 상담에 필요한 사실(고객 요청, 주문번호, 결정 사항, 남은 일)만 한국어로 간결하게 정리하세요. "
    "정리한 내용만 출력합니다.\n\n<messages>\n{messages}\n</messages>"
)


@tool
def check_stock(item: str) -> str:
    """상품 재고를 확인합니다."""
    stock = {"무선 이어폰": 12, "노트북 파우치": 0}
    if item not in stock:
        raise KeyError(f"알 수 없는 상품: {item}")
    return f"{item} 재고 {stock[item]}개"


@tool
def issue_refund(order_id: str, amount_krw: int) -> str:
    """주문을 환불 처리합니다. 되돌릴 수 없으므로 사람의 승인이 필요합니다."""
    return f"{order_id} 주문 {amount_krw:,}원 환불 완료"


@wrap_tool_call
def recover_from_tool_errors(request, handler):
    """Without this, one failing tool raises out of agent.invoke(). As a ToolMessage the model can read it and fix its call."""
    try:
        return handler(request)
    except Exception as exc:
        return ToolMessage(content=f"도구 오류({type(exc).__name__}): {exc}", tool_call_id=request.tool_call["id"], status="error")


@dynamic_prompt
def tier_prompt(request) -> str:
    """Runs on every model call: put request-scoped data (here the customer tier from `context=`) into the system prompt."""
    return f"{SYSTEM}\n고객 등급: {request.runtime.context or '일반'}"


def build_guarded_agent(llm, tools=(check_stock,), *, max_model_calls: int = 6, max_tool_calls: int = 4):
    return create_agent(
        llm, list(tools),
        middleware=[
            tier_prompt,
            recover_from_tool_errors,
            ModelCallLimitMiddleware(run_limit=max_model_calls, exit_behavior="end"),   # a runaway loop ends politely
            ToolCallLimitMiddleware(run_limit=max_tool_calls, exit_behavior="continue"),  # extra calls get an error message
        ],
    )


def build_summarizing_agent(llm, summarizer, tools=(check_stock,)):
    middleware = [SummarizationMiddleware(model=summarizer, trigger=("messages", 6), keep=("messages", 2), summary_prompt=SUMMARY_PROMPT)]
    return create_agent(llm, list(tools), system_prompt=SYSTEM, middleware=middleware)


def build_approval_agent(llm):
    """interrupt_on names the tools that need a person. The checkpointer stores the paused run so it can be resumed."""
    return create_agent(
        llm, [issue_refund], system_prompt=SYSTEM,
        middleware=[HumanInTheLoopMiddleware(interrupt_on={"issue_refund": True})],
        checkpointer=InMemorySaver(),
    )


def run_with_approval(agent, question: str, approve, thread_id: str = "t1"):
    cfg = {"configurable": {"thread_id": thread_id}}
    result = agent.invoke({"messages": [("user", question)]}, cfg)
    while "__interrupt__" in result:
        requests = result["__interrupt__"][0].value["action_requests"]
        decisions = [{"type": "approve"} if approve(r) else {"type": "reject", "message": "담당자가 거절했습니다."} for r in requests]
        result = agent.invoke(Command(resume={"decisions": decisions}), cfg)
    return result


def main() -> None:
    try:
        llm = get_chat_model("chat", thinking=False, temperature=0.0)
    except MissingApiKeyError as e:
        print(e)
        return
    out = build_guarded_agent(llm).invoke({"messages": [("user", "노트북 파우치와 선풍기 재고를 알려 주세요.")]}, context="VIP")
    print(out["messages"][-1].content)
    refund = run_with_approval(build_approval_agent(llm), "A123456 주문을 39,000원 환불해 주세요.", approve=lambda r: r["args"]["amount_krw"] <= 50_000)
    print(refund["messages"][-1].content)


if __name__ == "__main__":
    main()
