"""Subgraphs: one that shares state keys with its parent (added as a node) and one with its own state (called from a node)."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model


class Parent(TypedDict):
    question: str
    draft: str
    approved: bool
    english: str


class Review(TypedDict):  # same key names as Parent -> the compiled graph can be a node as-is
    draft: str
    approved: bool


class Translate(TypedDict):  # different keys -> needs a wrapper node that maps state in and out
    text: str
    english: str


def build_review(llm):
    def check(state: Review) -> dict:
        return {"approved": 20 <= len(state["draft"]) <= 120}

    def revise(state: Review) -> dict:
        fixed = llm.invoke([("system", "다음 답변을 40~100자 한국어 존댓말로 고쳐 쓰세요."), ("user", state["draft"])])
        return {"draft": fixed.content.strip(), "approved": True}

    g = StateGraph(Review)
    g.add_node("check", check)
    g.add_node("revise", revise)
    g.add_edge(START, "check")
    g.add_conditional_edges("check", lambda s: END if s["approved"] else "revise", ["revise", END])
    g.add_edge("revise", END)
    return g.compile()


def build_translator(llm):
    g = StateGraph(Translate)
    g.add_node("translate", lambda s: {"english": llm.invoke([("system", "Translate to natural English. Output only the translation."), ("user", s["text"])]).content.strip()})
    g.add_edge(START, "translate")
    g.add_edge("translate", END)
    return g.compile()


def build_graph(llm):
    review, translator = build_review(llm), build_translator(llm)

    def write(state: Parent) -> dict:
        return {"draft": llm.invoke([("system", "한국어로 답하세요."), ("user", state["question"])]).content.strip()}

    def to_english(state: Parent) -> dict:
        return {"english": translator.invoke({"text": state["draft"]})["english"]}

    g = StateGraph(Parent)
    g.add_node("write", write)
    g.add_node("review", review)  # shared-state subgraph
    g.add_node("to_english", to_english)  # private-state subgraph, called by hand
    g.add_edge(START, "write")
    g.add_edge("write", "review")
    g.add_edge("review", "to_english")
    g.add_edge("to_english", END)
    return g.compile()


def demo(llm) -> None:
    app = build_graph(llm)
    for ns, update in app.stream({"question": "환불은 얼마나 걸리나요?"}, stream_mode="updates", subgraphs=True):
        where = "parent" if not ns else "subgraph " + ns[0].split(":")[0]  # ns = ("review:<task id>",) inside a subgraph
        print(f"{where:20} {list(update)}")
    print(app.invoke({"question": "배송은 며칠 걸리나요?"})["english"])


def main() -> None:
    try:
        llm = get_chat_model("cheap")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(llm)


if __name__ == "__main__":
    main()
