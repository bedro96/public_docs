"""Hello graph: state -> nodes -> edges, one Qwen node, and the same graph drawn as Mermaid and DOT."""
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model


class State(TypedDict):
    question: str
    answer: str


def build_graph(llm):
    def ask(state: State) -> dict:
        reply = llm.invoke([("system", "한국어 존댓말로 한 문장만 답하세요."), ("user", state["question"])])
        return {"answer": reply.content}

    def decorate(state: State) -> dict:
        return {"answer": f"[답변] {state['answer'].strip()}"}

    g = StateGraph(State)
    g.add_node("ask", ask)
    g.add_node("decorate", decorate)
    g.add_edge(START, "ask")
    g.add_edge("ask", "decorate")
    g.add_edge("decorate", END)
    return g.compile()


def to_dot(compiled) -> str:
    """Graphviz source for the doc: draw_mermaid() is a string too, but DOT is what the book build renders offline."""
    graph = compiled.get_graph()
    lines = ["digraph G {", "  rankdir=LR;"]
    lines += [f'  "{n}";' for n in graph.nodes]
    for e in graph.edges:
        style = " [style=dashed]" if e.conditional else ""
        lines.append(f'  "{e.source}" -> "{e.target}"{style};')
    return "\n".join(lines + ["}"])


def demo(llm) -> None:
    app = build_graph(llm)
    for step in app.stream({"question": "LangGraph 를 한 문장으로 소개해 주세요."}, stream_mode="updates"):
        print("superstep:", step)  # {node name: the partial state that node returned}
    print(app.invoke({"question": "상태(state)란 무엇인가요?"}))
    print(app.get_graph().draw_mermaid())
    print(to_dot(app))


def main() -> None:
    try:
        llm = get_chat_model("cheap")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(llm)


if __name__ == "__main__":
    main()
