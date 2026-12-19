"""State design: reducers, input/output schemas, private state and a Pydantic state. No model call: runs offline."""
from typing import Annotated, TypedDict

from langchain_core.messages import AIMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from pydantic import BaseModel, Field


def merge_facts(old: dict, new: dict) -> dict:
    """Custom reducer: shallow-merge dicts, so two parallel nodes can each add their own keys."""
    return {**(old or {}), **(new or {})}


def keep_unique(old: list[str], new: list[str]) -> list[str]:
    return list(dict.fromkeys([*(old or []), *(new or [])]))


class Overall(MessagesState):
    facts: Annotated[dict, merge_facts]
    tags: Annotated[list[str], keep_unique]
    scratch: str  # only in Overall: neither an input nor an output key
    draft: str


class In(TypedDict):
    messages: list
    draft: str


class Out(TypedDict):
    messages: list
    facts: dict
    tags: list[str]


class Scratch(TypedDict):  # the private input of one node
    scratch: str


def build_graph():
    def a(state: Overall) -> dict:
        return {"facts": {"city": "서울"}, "tags": ["a", "공통"], "scratch": "a 의 메모"}

    def b(state: Overall) -> dict:
        return {"facts": {"weather": "맑음"}, "tags": ["b", "공통"]}

    def c(state: Scratch) -> dict:  # sees only `scratch`; nothing else is passed in
        return {"messages": [AIMessage(f"메모에는 '{state['scratch']}' 라고 적혀 있습니다.")]}

    g = StateGraph(Overall, input_schema=In, output_schema=Out)
    g.add_node("a", a)
    g.add_node("b", b)
    g.add_node("c", c, input_schema=Scratch)
    g.add_edge(START, "a")
    g.add_edge(START, "b")  # a and b run in the same superstep; both write facts/tags -> reducers merge
    g.add_edge(["a", "b"], "c")
    g.add_edge("c", END)
    return g.compile()


class Ticket(BaseModel):
    title: str
    priority: int = Field(ge=1, le=5, default=3)
    notes: list[str] = []


def build_pydantic_graph():
    def triage(state: Ticket) -> dict:
        return {"priority": min(5, state.priority + 1), "notes": [*state.notes, "자동 분류됨"]}

    g = StateGraph(Ticket)
    g.add_node("triage", triage)
    g.add_edge(START, "triage")
    g.add_edge("triage", END)
    return g.compile()


def main() -> None:
    out = build_graph().invoke({"messages": [("user", "안녕")], "draft": "초안"})
    print("output keys:", sorted(out))  # `scratch` and `draft` are not in Out
    print("facts:", out["facts"], "| tags:", out["tags"])
    print("last:", out["messages"][-1].content)
    print(build_pydantic_graph().invoke({"title": "로그인 오류", "priority": 4}))
    try:
        build_pydantic_graph().invoke({"title": "x", "priority": 9})
    except Exception as exc:
        print("validation error:", type(exc).__name__)


if __name__ == "__main__":
    main()
