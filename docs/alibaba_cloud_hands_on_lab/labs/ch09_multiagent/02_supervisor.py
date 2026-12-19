"""Supervisor pattern built by hand: structured routing decision -> Command(goto=...) -> worker agents -> back to the supervisor."""
import ast
import operator
from typing import Literal

from langchain.agents import create_agent
from langchain_core.messages import AIMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command
from pydantic import BaseModel, Field

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_structured_model

MEMBERS = ("researcher", "calculator", "writer")
NOTES = [
    "한빛정밀 1단계 예산은 12억 원입니다.",
    "한빛정밀 시범 라인의 연간 절감액은 약 5억 2천만 원입니다.",
    "한빛정밀 연간 운영비는 약 1억 8천만 원입니다.",
]
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


class Router(BaseModel):
    next: Literal["researcher", "calculator", "writer", "FINISH"] = Field(description="다음에 일할 담당자. 모두 끝나면 FINISH")
    reason: str = Field(description="그렇게 고른 이유 한 문장")


class TeamState(MessagesState):
    hops: int


@tool
def search_notes(query: str) -> str:
    """사내 메모에서 키워드가 들어 있는 문장을 찾는다."""
    hits = [n for n in NOTES if any(word in n for word in query.split())]
    return "\n".join(hits) or "관련 메모가 없습니다."


@tool
def calc(expression: str) -> str:
    """사칙연산 수식을 계산한다. 예: (5.2-1.8)/12"""
    def ev(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](ev(node.left), ev(node.right))
        raise ValueError("사칙연산만 지원합니다")  # never eval() model-written text

    return str(round(ev(ast.parse(expression, mode="eval").body), 4))


def worker_node(name: str, runner):
    def node(state: TeamState) -> Command[Literal["supervisor"]]:
        result = runner.invoke({"messages": state["messages"]})
        # message hygiene: the tool calls and tool results stay inside the worker; the team sees one short answer
        return Command(goto="supervisor", update={"messages": [AIMessage(result["messages"][-1].content, name=name)]})

    return node


def build_supervisor(router, workers: dict, max_hops: int = 6):
    """`router` returns a Router; `workers` maps member name -> chat model."""
    runners = {
        "researcher": create_agent(workers["researcher"], tools=[search_notes], system_prompt="사내 메모를 검색해 사실만 짧게 정리합니다."),
        "calculator": create_agent(workers["calculator"], tools=[calc], system_prompt="필요한 계산을 calc 도구로 수행하고 결과만 보고합니다."),
        "writer": create_agent(workers["writer"], tools=[], system_prompt="지금까지의 사실로 한국어 존댓말 한 문단을 씁니다."),
    }

    def supervisor(state: TeamState) -> Command[Literal["researcher", "calculator", "writer", "__end__"]]:
        hops = state.get("hops", 0)
        if hops >= max_hops:
            return Command(goto=END, update={"messages": [AIMessage("최대 단계에 도달해 멈춥니다.", name="supervisor")]})
        prompt = SystemMessage(f"당신은 팀장입니다. 담당자: {', '.join(MEMBERS)}. 다음에 누가 일할지 고르고, 최종 문단이 나오면 FINISH 하세요.")
        decision: Router = router.invoke([prompt, *state["messages"]])
        goto = END if decision.next == "FINISH" else decision.next
        return Command(goto=goto, update={"hops": hops + 1})

    g = StateGraph(TeamState)
    g.add_node("supervisor", supervisor, destinations=(*MEMBERS, END))
    for name, runner in runners.items():
        g.add_node(name, worker_node(name, runner))
    g.add_edge(START, "supervisor")
    return g.compile()


def demo(router, workers: dict) -> None:
    app = build_supervisor(router, workers)
    out = app.invoke({"messages": [("user", "1단계 예산 대비 연간 순절감액(절감액-운영비) 비율을 계산해 한 문단으로 보고해 주세요.")], "hops": 0})
    for m in out["messages"][1:]:
        print(f"[{m.name}] {m.content}")
    print("hops:", out["hops"])


def main() -> None:
    try:
        router = get_structured_model(Router, "chat")
        workers = {"researcher": get_chat_model("cheap"), "calculator": get_chat_model("cheap"), "writer": get_chat_model("chat")}
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(router, workers)


if __name__ == "__main__":
    main()
