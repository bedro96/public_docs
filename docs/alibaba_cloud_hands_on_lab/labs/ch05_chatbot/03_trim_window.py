"""Chapter 05, step 4: the model sees a token-budgeted window, the checkpoint keeps everything."""
from __future__ import annotations

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, trim_messages
from langgraph.checkpoint.memory import InMemorySaver

from chat_core import approx_tokens, build_graph, live_picker
from qwenlab.config import MissingApiKeyError

FILLER = [
    ("열람실은 몇 시까지 여나요?", "평일은 21시, 토요일은 17시까지 운영합니다."),
    ("대출 연장은 몇 번 가능한가요?", "1회, 7일까지 연장할 수 있습니다."),
    ("회원증을 잃어버렸어요.", "도서관 대표번호로 분실 신고를 해 주세요."),
    ("예약한 책은 며칠 보관되나요?", "정확한 내용은 도서관 대표번호로 확인해 주세요."),
]


def make_history(turns: int) -> list[BaseMessage]:
    msgs: list[BaseMessage] = [HumanMessage("저는 민수입니다. 이름을 기억해 주세요."),
                               AIMessage("네, 민수님. 무엇을 도와드릴까요?")]
    for i in range(turns):
        question, answer = FILLER[i % len(FILLER)]
        msgs += [HumanMessage(question), AIMessage(answer)]
    return msgs


def window(messages: list[BaseMessage], budget: int) -> list[BaseMessage]:
    """Same arguments as chat_core: keep the newest turns, and never start the window on an AI message."""
    return trim_messages(messages, max_tokens=budget, token_counter=approx_tokens, strategy="last", start_on="human")


def report(messages: list[BaseMessage], budget: int) -> str:
    kept = window(messages, budget)
    return (f"전체 {len(messages)}개 메시지 ≈{approx_tokens(messages)} 토큰 → 창 {len(kept)}개 ≈{approx_tokens(kept)} 토큰 "
            f"(예산 {budget}) · 첫 메시지 {'유지' if messages[0] in kept else '탈락'}")


def ask_after_trim(pick, history: list[BaseMessage], budget: int) -> str:
    graph = build_graph(pick, max_tokens=budget, checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "long"}}
    graph.update_state(config, {"messages": history}, as_node="chat")  # seed the thread without any model call
    out = graph.invoke({"messages": [("user", "제 이름이 뭐라고 했죠?")]}, config)
    return out["messages"][-1].text


def main() -> None:
    history = make_history(turns=12)
    for budget in (1000, 200):
        print(report(history, budget))
    try:
        pick = live_picker()
    except MissingApiKeyError as exc:
        print(exc)
        return
    print("[예산 200]", ask_after_trim(pick, history, 200))


if __name__ == "__main__":
    main()
