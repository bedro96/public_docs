"""Streaming modes on one graph: values, updates, messages, custom (get_stream_writer), debug, and a UI-style combination."""
from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model


class State(TypedDict):
    question: str
    context: str
    answer: str


def build_graph(llm):
    def retrieve(state: State) -> dict:
        emit = get_stream_writer()  # whatever you pass arrives in stream_mode="custom"
        emit({"progress": "문서 검색 중"})
        emit({"progress": "문서 2건 찾음"})
        return {"context": "환불은 영업일 기준 3일 이내에 처리됩니다."}

    def answer(state: State) -> dict:
        reply = llm.invoke(f"문서: {state['context']}\n질문: {state['question']}\n한국어 존댓말로 한 문장으로 답하세요.")
        return {"answer": reply.content}

    g = StateGraph(State)
    g.add_node("retrieve", retrieve)
    g.add_node("answer", answer)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "answer")
    g.add_edge("answer", END)
    return g.compile()


def demo(llm) -> None:
    app = build_graph(llm)
    inp = {"question": "환불은 얼마나 걸리나요?"}
    print("values  :", [list(s) for s in app.stream(inp, stream_mode="values")])
    print("updates :", [list(u) for u in app.stream(inp, stream_mode="updates")])
    print("custom  :", list(app.stream(inp, stream_mode="custom")))
    tokens = [(c.content, meta["langgraph_node"]) for c, meta in app.stream(inp, stream_mode="messages") if c.content]
    print("messages:", "".join(t for t, _ in tokens), "<-", {n for _, n in tokens})  # empty end-marker chunks are filtered out
    print("debug   :", [e["type"] for e in app.stream(inp, stream_mode="debug")])
    print("--- what a chat UI usually wants: updates + messages + custom in one loop")
    for mode, chunk in app.stream(inp, stream_mode=["updates", "messages", "custom"]):
        if mode == "custom":
            print("[상태]", chunk["progress"])
        elif mode == "updates":
            print("[노드 완료]", list(chunk))
        elif chunk[0].content:
            print("[토큰]", repr(chunk[0].content))


def main() -> None:
    try:
        llm = get_chat_model("cheap")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(llm)


if __name__ == "__main__":
    main()
