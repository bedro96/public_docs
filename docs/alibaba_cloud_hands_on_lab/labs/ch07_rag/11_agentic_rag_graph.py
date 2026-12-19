"""Step 10 - agentic RAG as a LangGraph: route -> retrieve -> grade -> (rewrite & retry, max 2) -> generate -> self-check.

`--mock`: four scenarios, ScriptedChatModel as the LLMs, real retrieval over FakeDashScope embeddings. `--mermaid` prints the graph.
Live: route/grade/check use the cheap model, rewrite/answer the main one."""
import sys
from pathlib import Path
from typing import Any, TypedDict

sys.path.insert(0, str(Path(__file__).parent))
from common import build_store, get_backends, load_chunks, run_main, wants_mock  # noqa: E402
from generation import NOT_FOUND, build_messages  # noqa: E402
from hybrid import BM25, hybrid_search  # noqa: E402
from langchain_core.documents import Document  # noqa: E402
from langgraph.graph import END, START, StateGraph  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402
from qwenlab.fakes import ScriptedChatModel  # noqa: E402
from qwenlab.models import get_chat_model  # noqa: E402

MAX_REWRITES = 2


class Route(BaseModel):
    needs_retrieval: bool = Field(description="사내 문서를 찾아봐야 답할 수 있는 질문이면 true, 인사·잡담이면 false")


class Grade(BaseModel):
    relevant: bool = Field(description="검색된 문서에 질문의 답이 들어 있으면 true")


class Check(BaseModel):
    grounded: bool = Field(description="답변의 모든 사실이 문서에 근거하면 true")


class RagState(TypedDict, total=False):
    question: str
    query: str
    docs: list[Document]
    rewrites: int
    answer: str
    route: str


def build_graph(search, cheap: Any, chat: Any):
    """`search(query) -> list[Document]`; `cheap` / `chat` are chat models (structured output is derived from `cheap`)."""
    route_llm = cheap.with_structured_output(Route, method="function_calling")
    grade_llm = cheap.with_structured_output(Grade, method="function_calling")
    check_llm = cheap.with_structured_output(Check, method="function_calling")

    def route(s: RagState):
        return {"route": "retrieve" if route_llm.invoke(s["question"]).needs_retrieval else "chitchat", "query": s["question"], "rewrites": 0}

    retrieve = lambda s: {"docs": search(s["query"])}  # noqa: E731

    def grade(s: RagState):
        ctx = "\n".join(d.page_content[:200] for d in s["docs"])
        return {"route": "generate" if grade_llm.invoke(f"질문: {s['query']}\n문서:\n{ctx}").relevant else "retry"}

    def rewrite(s: RagState):
        prompt = f"검색이 잘 되도록 질문을 다른 표현(동의어, 정식 용어)으로 한 문장으로 다시 쓰세요. 질문: {s['query']}"
        return {"query": chat.invoke(prompt).content.strip(), "rewrites": s["rewrites"] + 1}

    def generate(s: RagState):
        return {"answer": chat.invoke(build_messages(s["question"], s["docs"])).content}

    def self_check(s: RagState):
        ctx = "\n".join(d.page_content for d in s["docs"])
        ok = check_llm.invoke(f"문서:\n{ctx}\n\n답변: {s['answer']}").grounded
        return {"route": "done" if ok else "ungrounded"}

    chitchat = lambda s: {"answer": chat.invoke(s["question"]).content}  # noqa: E731
    no_answer = lambda s: {"answer": NOT_FOUND}  # noqa: E731

    g = StateGraph(RagState)
    for name, fn in [("route", route), ("retrieve", retrieve), ("grade", grade), ("rewrite", rewrite), ("generate", generate),
                     ("self_check", self_check), ("chitchat", chitchat), ("no_answer", no_answer)]:
        g.add_node(name, fn)
    g.add_edge(START, "route")
    g.add_conditional_edges("route", lambda s: s["route"], {"retrieve": "retrieve", "chitchat": "chitchat"})
    g.add_edge("retrieve", "grade")
    after_grade = lambda s: s["route"] if s["route"] == "generate" else ("rewrite" if s["rewrites"] < MAX_REWRITES else "no_answer")  # noqa: E731
    g.add_conditional_edges("grade", after_grade, {"generate": "generate", "rewrite": "rewrite", "no_answer": "no_answer"})
    g.add_edge("rewrite", "retrieve")
    g.add_edge("generate", "self_check")
    g.add_conditional_edges("self_check", lambda s: s["route"], {"done": END, "ungrounded": "no_answer"})
    g.add_edge("chitchat", END)
    g.add_edge("no_answer", END)
    return g.compile()


SCENARIOS = [  # (question, cheap decisions, chat replies)
    ("안녕하세요!", [Route(needs_retrieval=False)], ["안녕하세요! 무엇을 도와드릴까요?"]),
    ("연차휴가는 며칠 전에 신청하나요?", [Route(needs_retrieval=True), Grade(relevant=True), Check(grounded=True)],
     ["사용 희망일 3영업일 전까지 신청합니다. [01_취업규칙_휴가.md §제3조]"]),
    ("에어컨 필터 갈아 끼우는 시기는?", [Route(needs_retrieval=True), Grade(relevant=False), Grade(relevant=True), Check(grounded=True)],
     ["공기청정기 필터 교체 주기는 몇 개월인가요?", "약 12개월입니다. [04_제품매뉴얼_스마트공기청정기.md §제3장]"]),
    ("작년 영업이익은 얼마였나요?", [Route(needs_retrieval=True)] + [Grade(relevant=False)] * 3, ["영업이익 실적은?", "연간 영업이익 공시 금액은?"]),
]


def main() -> None:
    mock = wants_mock()
    backends = get_backends(mock)
    chunks = load_chunks()
    store, bm25 = build_store(backends.embeddings, chunks), BM25(chunks)
    search = lambda q: hybrid_search(store, bm25, q, k=4)  # noqa: E731
    if not mock:
        graph = build_graph(search, get_chat_model("cheap", temperature=0.0), get_chat_model("chat", temperature=0.0))
        print(graph.invoke({"question": input("질문> ")})["answer"])
        return
    for question, decisions, replies in SCENARIOS:
        graph = build_graph(search, ScriptedChatModel(responses=decisions), ScriptedChatModel(responses=replies))
        steps = list(graph.stream({"question": question}, stream_mode="updates"))  # one run: the scripted LLMs are consumed
        path = [name for step in steps for name in step]
        final = next(upd["answer"] for step in reversed(steps) for upd in step.values() if "answer" in upd)
        print(f"\nQ. {question}\n  경로: {' > '.join(path)}\n  답변: {final}")
    print(graph.get_graph().draw_mermaid() if "--mermaid" in sys.argv else "", end="")


if __name__ == "__main__":
    run_main(main)
