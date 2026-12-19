"""Case 1 · run the customer-service agent against real Qwen models (needs DASHSCOPE_API_KEY)."""
from __future__ import annotations

import sys
from datetime import date

from cs_graph import build_graph, close, resume, send
from cs_tools import OrderDb, TicketStore, build_faq_retriever
from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_embeddings

DEMO = [
    "배송비는 얼마인가요?",
    "내 주문 상태 알려 주세요. 주문번호 DB-20261215-0001, 휴대전화 뒤 4자리는 5678 입니다.",
    "DB-20261210-0002 환불해 주세요. 뒤 4자리는 6789예요. 오븐이 너무 시끄러워서 정말 화가 납니다!",
]


def ask_human(pending: dict) -> dict:
    print(f"\n[상담원 승인 요청] 주문 {pending['order_no']} · {pending['amount']:,}원 · 사유 {pending['reasons']}\n초안: {pending['draft']}")
    if not sys.stdin.isatty():
        print("(대화형 터미널이 아니어서 '거절'로 처리합니다)")
        return {"action": "reject"}
    answer = input("승인=y / 거절=n / 고친 답변을 직접 입력: ").strip()
    if answer.lower() == "y":
        return {"action": "approve"}
    return {"action": "reject"} if answer.lower() in ("", "n") else {"action": "edit", "text": answer}


def main() -> None:
    try:
        fast, chat = get_chat_model("cheap"), get_chat_model("chat")
        retriever = build_faq_retriever(get_embeddings())
    except MissingApiKeyError as err:
        print(err)
        return
    tickets = TicketStore()
    # Fixed date so the sample orders (delivered 2026-12) stay inside the 7-day window.
    app = build_graph(fast, chat, retriever, OrderDb.load(), tickets, today=date(2026, 12, 19))
    for text in DEMO:
        print(f"\n고객: {text}")
        turn = send(app, "demo", text)
        if turn.pending:
            turn = resume(app, "demo", ask_human(turn.pending))
        print(f"상담원: {turn.reply}")
    print("\nCSAT 요약:", close(app, "demo").state["csat"])
    print("생성된 티켓:", list(tickets.tickets.values()))


if __name__ == "__main__":
    main()
