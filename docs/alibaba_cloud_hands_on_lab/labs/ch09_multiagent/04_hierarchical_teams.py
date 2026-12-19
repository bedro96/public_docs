"""Hierarchical teams: a supervisor of supervisors. A team is just a callable, so the same factory builds every level."""
from typing import Callable, Literal

from langchain_core.messages import AIMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command
from pydantic import BaseModel

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model, get_structured_model


class Route(BaseModel):
    next: str  # a member name or FINISH
    reason: str = ""


class TeamState(MessagesState):
    hops: int


def make_team(members: dict[str, Callable[[list], str]], router, max_hops: int = 4):
    """members: name -> function(messages) -> one answer string. Returns a compiled graph with its own supervisor."""

    def supervisor(state: TeamState) -> Command:
        hops = state.get("hops", 0)
        choice = "FINISH" if hops >= max_hops else router.invoke([SystemMessage(f"팀원: {list(members)}. 일이 끝나면 FINISH."), *state["messages"]]).next
        if choice not in members:  # FINISH, or a name that does not exist -> stop instead of crashing
            return Command(goto=END)
        return Command(goto=choice, update={"hops": hops + 1})

    def member_node(name: str, fn):
        def node(state: TeamState) -> Command[Literal["supervisor"]]:
            return Command(goto="supervisor", update={"messages": [AIMessage(fn(state["messages"]), name=name)]})

        return node

    g = StateGraph(TeamState)
    g.add_node("supervisor", supervisor, destinations=(*members, END))
    for name, fn in members.items():
        g.add_node(name, member_node(name, fn))
    g.add_edge(START, "supervisor")
    return g.compile()


def llm_member(prompt: str, model) -> Callable[[list], str]:
    return lambda msgs: model.invoke([SystemMessage(prompt), *msgs]).content


def team_member(team) -> Callable[[list], str]:
    # the parent only receives the last message of the child team: its inner chatter never reaches the top transcript
    return lambda msgs: team.invoke({"messages": msgs})["messages"][-1].content


def build_company(routers: dict, models: dict):
    research = make_team(
        {"searcher": llm_member("자료 조사 담당입니다. 핵심 사실 두 가지를 적습니다.", models["searcher"]),
         "analyst": llm_member("분석 담당입니다. 사실에서 시사점 한 가지를 냅니다.", models["analyst"])},
        routers["research"],
    )
    writing = make_team(
        {"drafter": llm_member("초안 담당입니다. 세 문장으로 씁니다.", models["drafter"]),
         "editor": llm_member("편집 담당입니다. 존댓말로 다듬어 최종본만 출력합니다.", models["editor"])},
        routers["writing"],
    )
    return make_team({"research_team": team_member(research), "writing_team": team_member(writing)}, routers["top"])


def demo(routers: dict, models: dict) -> None:
    out = build_company(routers, models).invoke({"messages": [("user", "스마트 팩토리 도입 효과를 한 문단으로 정리해 주세요.")]})
    for m in out["messages"][1:]:
        print(f"[{m.name}] {m.content}")
    print("top-level hops:", out["hops"])  # the inner supervisors' hops and messages are not in this transcript


def main() -> None:
    try:
        routers = {k: get_structured_model(Route, "cheap") for k in ("research", "writing", "top")}
        models = {"searcher": get_chat_model("cheap"), "analyst": get_chat_model("cheap"), "drafter": get_chat_model("cheap"), "editor": get_chat_model("chat")}
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] {exc}")
        return
    demo(routers, models)


if __name__ == "__main__":
    main()
