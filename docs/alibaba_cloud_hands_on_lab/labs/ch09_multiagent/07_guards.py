"""Guards for supervisor loops: max hops, a repeated-delegation detector, hallucinated agent names, and a budget cap."""
from typing import Callable

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.types import Command
from pydantic import BaseModel
from usage_trace import UsageTrace, scripted_as, with_usage

from qwenlab.config import MissingApiKeyError
from qwenlab.fakes import ScriptedChatModel
from qwenlab.models import get_chat_model, get_structured_model


class Decision(BaseModel):
    next: str


class GuardedState(MessagesState):
    hops: int
    trail: list[str]  # who was picked, in order
    stop_reason: str


class BudgetExceeded(Exception):
    pass


def choose(router, messages: list, members: tuple[str, ...], tries: int = 2, before_call: Callable[[], None] = lambda: None) -> str | None:
    """Ask the router; if it names someone who does not exist, say so and ask once more. None = give up.
    `before_call` runs before EVERY attempt: a retry is a paid call too."""
    allowed = (*members, "FINISH")
    prompt = SystemMessage(f"팀원: {list(members)}. 일이 끝나면 FINISH. 목록에 있는 이름만 사용하세요.")
    for _ in range(tries):
        before_call()
        name = router.invoke([prompt, *messages]).next
        if name in allowed:
            return name
        messages = [*messages, HumanMessage(f"'{name}' 은(는) 없는 담당자입니다. 반드시 {list(allowed)} 중에서 고르세요.")]
    return None


def build_guarded(router, workers: dict[str, Callable[[list], str]], *, max_hops: int = 6, max_repeat: int = 2, budget_usd: float | None = None, trace: UsageTrace | None = None):
    if budget_usd is not None and trace is None:
        raise ValueError("budget_usd needs trace=UsageTrace(): without a usage source the cap could never trigger")
    members = tuple(workers)

    def stop(reason: str) -> Command:
        return Command(goto=END, update={"stop_reason": reason, "messages": [AIMessage(f"중단했습니다: {reason}", name="supervisor")]})

    def check_budget() -> None:
        if budget_usd is not None and trace.total_cost >= budget_usd:
            raise BudgetExceeded  # called BEFORE every paid call (router, router retry, worker): the cap overshoots by at most the call already in flight

    def supervisor(state: GuardedState) -> Command:
        hops, trail = state.get("hops", 0), state.get("trail", [])
        if hops >= max_hops:
            return stop("max_hops")
        try:
            name = choose(router, state["messages"], members, before_call=check_budget)
        except BudgetExceeded:
            return stop("budget")
        if name is None:
            return stop("unknown_agent")
        if name == "FINISH":
            return Command(goto=END, update={"stop_reason": "finished"})
        if trail[-max_repeat:] == [name] * max_repeat:
            return stop("delegation_loop")
        return Command(goto=name, update={"hops": hops + 1, "trail": [*trail, name]})

    def node(name: str, fn):
        def run(state: GuardedState) -> Command:
            try:
                check_budget()  # the router's own (retried) calls may have used the budget up since the supervisor looked
            except BudgetExceeded:
                return stop("budget")
            return Command(goto="supervisor", update={"messages": [AIMessage(fn(state["messages"]), name=name)]})

        return run

    g = StateGraph(GuardedState)
    g.add_node("supervisor", supervisor, destinations=(*members, END))
    for name, fn in workers.items():
        g.add_node(name, node(name, fn))
    g.add_edge(START, "supervisor")
    graph = g.compile()
    return graph.with_config(callbacks=[trace]) if trace is not None else graph  # a forgotten config={"callbacks": [trace]} must not blind the cap


def scripted_router(*names: str):
    return ScriptedChatModel(responses=[{"next": n} for n in names], repeat_last=True).with_structured_output(Decision)


def demo() -> None:
    echo = {"researcher": lambda msgs: "조사 결과를 다시 정리했습니다.", "writer": lambda msgs: "초안입니다."}
    ask = {"messages": [("user", "보고서를 써 주세요.")]}
    cases = [("loop", ("researcher",), {}), ("bad name", ("data_scientist",), {}), ("corrected", ("data_scientist", "writer", "FINISH"), {}),
             ("max hops", ("researcher", "writer", "researcher", "writer"), {"max_hops": 3})]
    for label, names, options in cases:
        out = build_guarded(scripted_router(*names), echo, **options).invoke(ask)
        print(f"{label:<10}->", out["stop_reason"], out.get("trail", []))

    trace = UsageTrace()
    expensive = scripted_as("qwen4-max", [with_usage("긴 답변", 1_000, 2_000)], repeat_last=True)  # about $0.0105 per call
    workers = {"researcher": lambda msgs: expensive.invoke(msgs).content, "writer": lambda msgs: expensive.invoke(msgs).content}
    out = build_guarded(scripted_router("researcher", "writer"), workers, budget_usd=0.02, trace=trace).invoke(ask)
    print(f"budget    -> {out['stop_reason']} after {len(trace.rows)} paid calls, ${trace.total_cost:.4f} (cap $0.02)")


def main() -> None:
    demo()  # fully scripted: the guards are plain code, they need no model to be demonstrated
    try:
        router = get_structured_model(Decision, "cheap")
    except MissingApiKeyError as exc:
        print(f"[건너뜀 / skipped] 실제 모델 라우터 예제: {exc}")
        return
    workers = {"researcher": lambda msgs: get_chat_model("cheap").invoke(msgs).content, "writer": lambda msgs: get_chat_model("chat").invoke(msgs).content}
    out = build_guarded(router, workers, max_hops=4).invoke({"messages": [("user", "스마트 팩토리 도입 효과를 두 문장으로 알려 주세요.")]})
    print("live router ->", out["stop_reason"], out["trail"])


if __name__ == "__main__":
    main()
