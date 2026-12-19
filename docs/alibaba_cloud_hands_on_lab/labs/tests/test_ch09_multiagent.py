"""Chapter 09: supervisor, handoff/swarm, hierarchical teams, research team, tracing and guards. Scripted models, no network."""
import json

import pytest
from ch0809_helpers import fake_llm, load_script
from langchain_core.messages import AIMessage, ToolMessage
from qwenlab.fakes import FakeDashScope, ScriptedChatModel, tool_call_message
from usage_trace import UsageTrace, cost_usd, scripted_as, with_usage

cost = load_script("ch09_multiagent/01_cost_of_agents.py")
sup = load_script("ch09_multiagent/02_supervisor.py")
swarm = load_script("ch09_multiagent/03_handoff_swarm.py")
hier = load_script("ch09_multiagent/04_hierarchical_teams.py")
team = load_script("ch09_multiagent/05_research_team.py")
obs = load_script("ch09_multiagent/06_observability_cost.py")
guards = load_script("ch09_multiagent/07_guards.py")


def structured(model_cls, *answers):
    return ScriptedChatModel(responses=[{"next": a} if isinstance(a, str) else a for a in answers]).with_structured_output(model_cls)


# ---------------------------------------------------------------- 01 cost

def test_prices_give_the_numbers_quoted_in_the_chapter():
    assert cost_usd("qwen3.7-plus", 1000, 500) == pytest.approx(0.0012)
    assert cost_usd("qwen4-max", 1000, 500) == pytest.approx(0.00375)
    assert cost_usd("qwen3.8-flash", 1000, 500) == pytest.approx(0.000385)


def test_team_cost_grows_faster_than_the_number_of_hops():
    base = cost.single_agent()
    c2, c4, c8 = (cost.supervisor_team(h) for h in (2, 4, 8))
    assert c2 > base and (c8 / c4) > 2  # the transcript is re-sent every hop: superlinear
    assert cost.supervisor_team(6, worker="qwen3.7-plus") > cost.supervisor_team(6)  # worker model choice is the cheap lever


# ---------------------------------------------------------------- 02 supervisor

def supervisor_models():
    router = structured(sup.Router, {"next": "researcher", "reason": "사실"}, {"next": "calculator", "reason": "계산"},
                        {"next": "writer", "reason": "작성"}, {"next": "FINISH", "reason": "끝"})
    workers = {
        "researcher": ScriptedChatModel(responses=[tool_call_message("search_notes", {"query": "예산 절감액 운영비"}, "s1"), "예산 12억, 절감액 5.2억, 운영비 1.8억입니다."]),
        "calculator": ScriptedChatModel(responses=[tool_call_message("calc", {"expression": "(5.2-1.8)/12"}, "k1"), "비율은 약 0.2833입니다."]),
        "writer": ScriptedChatModel(responses=["순절감액 비율은 28.3%입니다."]),
    }
    return router, workers


def test_supervisor_routes_through_workers_and_finishes():
    router, workers = supervisor_models()
    out = sup.build_supervisor(router, workers).invoke({"messages": [("user", "비율을 보고해 주세요.")], "hops": 0})
    assert [m.name for m in out["messages"][1:]] == ["researcher", "calculator", "writer"]
    assert out["hops"] == 4 and out["messages"][-1].content == "순절감액 비율은 28.3%입니다."


def test_worker_tool_noise_stays_inside_the_worker():
    router, workers = supervisor_models()
    out = sup.build_supervisor(router, workers).invoke({"messages": [("user", "비율을 보고해 주세요.")], "hops": 0})
    assert not any(isinstance(m, ToolMessage) for m in out["messages"])
    assert all(not m.tool_calls for m in out["messages"] if isinstance(m, AIMessage))
    assert [type(m).__name__ for m in workers["writer"].calls[0]] == ["SystemMessage", "HumanMessage", "AIMessage", "AIMessage"]


def test_supervisor_max_hops_stops_the_run():
    router = structured(sup.Router, *[{"next": "writer", "reason": "계속"}] * 10)
    workers = {"researcher": ScriptedChatModel(responses=["x"]), "calculator": ScriptedChatModel(responses=["x"]),
               "writer": ScriptedChatModel(responses=["초안"], repeat_last=True)}
    out = sup.build_supervisor(router, workers, max_hops=3).invoke({"messages": [("user", "써 주세요")], "hops": 0})
    assert out["hops"] == 3 and out["messages"][-1].content == "최대 단계에 도달해 멈춥니다."


def test_calc_tool_refuses_anything_but_arithmetic():
    assert sup.calc.invoke({"expression": "(5.2-1.8)/12"}) == "0.2833"
    with pytest.raises(Exception, match="사칙연산"):
        sup.calc.invoke({"expression": "__import__('os').system('id')"})
    assert "12억" in sup.search_notes.invoke({"query": "예산"})


# ---------------------------------------------------------------- 03 handoff

def swarm_models(second="영업일 기준 3일 이내입니다."):
    return {
        "triage": ScriptedChatModel(responses=[tool_call_message("transfer_to_billing", {}, "h1")]),
        "billing": ScriptedChatModel(responses=["환불을 접수했습니다.", second]),
        "tech": ScriptedChatModel(responses=["x"]),
    }


def test_handoff_moves_control_and_the_next_agent_sees_a_valid_history():
    models = swarm_models()
    out = swarm.build_swarm(models).invoke({"messages": [("user", "환불받고 싶어요.")]})
    assert out["active"] == "billing" and out["messages"][-1].content == "환불을 접수했습니다."
    assert len(models["tech"].calls) == 0
    assert [type(m).__name__ for m in models["billing"].calls[0]] == ["SystemMessage", "HumanMessage", "AIMessage", "ToolMessage"]
    assert swarm.find_orphans(out["messages"]) == []


def test_handoff_without_the_ai_message_leaves_an_orphan_tool_message():
    out = swarm.build_swarm(swarm_models(), keep_tool_call=False).invoke({"messages": [("user", "환불받고 싶어요.")]})
    assert swarm.find_orphans(out["messages"]) == ["h1"]  # real APIs reject this history


def test_swarm_remembers_the_active_agent_between_turns():
    from langgraph.checkpoint.memory import InMemorySaver

    models = swarm_models()
    app = swarm.build_swarm(models, InMemorySaver())
    cfg = {"configurable": {"thread_id": "s"}}
    app.invoke({"messages": [("user", "환불받고 싶어요.")]}, cfg)
    out = app.invoke({"messages": [("user", "며칠 걸리나요?")]}, cfg)
    assert out["messages"][-1].content == "영업일 기준 3일 이내입니다." and len(models["triage"].calls) == 1


# ---------------------------------------------------------------- 04 hierarchy

def test_top_supervisor_sees_one_answer_per_team():
    routers = {"top": structured(hier.Route, "research_team", "writing_team", "FINISH"),
               "research": structured(hier.Route, "searcher", "analyst", "FINISH"),
               "writing": structured(hier.Route, "drafter", "editor", "FINISH")}
    models = {"searcher": ScriptedChatModel(responses=["사실 둘"]), "analyst": ScriptedChatModel(responses=["시사점 하나"]),
              "drafter": ScriptedChatModel(responses=["초안"]), "editor": ScriptedChatModel(responses=["최종본입니다."])}
    out = hier.build_company(routers, models).invoke({"messages": [("user", "정리해 주세요")]})
    assert [m.name for m in out["messages"][1:]] == ["research_team", "writing_team"]
    assert out["messages"][-1].content == "최종본입니다." and out["hops"] == 2
    assert [type(m).__name__ for m in models["editor"].calls[0]] == ["SystemMessage", "HumanMessage", "AIMessage", "AIMessage"]  # request + research_team summary + drafter: no tool noise


def test_team_with_an_unknown_member_name_stops_cleanly():
    team_graph = hier.make_team({"a": lambda msgs: "x"}, structured(hier.Route, "nobody"))
    out = team_graph.invoke({"messages": [("user", "시작")]})
    assert len(out["messages"]) == 1


# ---------------------------------------------------------------- 05 research team

def researcher_script(msgs):
    if any(isinstance(m, ToolMessage) for m in msgs):
        return "문서에 근거가 있습니다."
    q = [m for m in msgs if m.type == "human"][-1].content
    return tool_call_message("search_docs", {"query": q}, f"s{abs(hash(q)) % 10000}")


def research_models(critic_answers):
    planner = ScriptedChatModel(responses=[AIMessage("1. 도입 효과는 어떤가요?\n2. 비용은 얼마인가요?", additional_kwargs={"reasoning_content": "효과와 비용"})])
    writer = ScriptedChatModel(responses=[lambda msgs: f"보고서 v{sum(1 for _ in range(1))} (출처: 02_effects.md)"], repeat_last=True)
    critic = ScriptedChatModel(responses=critic_answers).with_structured_output(team.Critique)
    return planner, ScriptedChatModel(responses=[researcher_script], repeat_last=True), writer, critic


def test_search_finds_the_right_documents_in_korean():
    assert team.search("설비 가동률 효과")[0][0] == "02_effects.md"
    assert team.search("투자 회수 기간 비용")[0][0] == "03_cost.md"
    assert team.search("zzzzzz") == []


def test_parse_questions_and_source_check():
    assert team.parse_questions("1. 가\n2) 나\n- 다\n4. 라") == ["가", "나", "다"]
    assert team.parse_questions("그냥 한 줄") == ["그냥 한 줄"]
    assert team.check_sources("(출처: 02_effects.md) (출처: 99_made_up.md)") == ["99_made_up.md"]


def test_research_team_fans_out_collects_sources_and_keeps_reasoning_aside():
    planner, researcher, writer, critic = research_models([{"ok": True}])
    out = team.build_graph(planner, researcher, writer, critic).invoke({"topic": "스마트 팩토리", "findings": [], "revisions": 0})
    assert out["questions"] == ["도입 효과는 어떤가요?", "비용은 얼마인가요?"]
    assert len(out["findings"]) == 2 and all(f["sources"] for f in out["findings"])
    assert out["reasoning_log"] == ["효과와 비용"] and out["revisions"] == 1
    assert "효과와 비용" not in json.dumps([[m.content for m in call] for call in writer.calls], ensure_ascii=False)


def test_critic_loop_revises_at_most_twice_then_ships_what_it_has():
    planner, researcher, writer, critic = research_models([{"ok": False, "feedback": "근거 추가"}] * 10)
    out = team.build_graph(planner, researcher, writer, critic, max_revisions=2).invoke({"topic": "t", "findings": [], "revisions": 0})
    assert out["revisions"] == 3 and len(writer.calls) == 3  # first draft + two revisions
    assert "근거 추가" in writer.calls[1][-1].content  # the critic's feedback reaches the writer


def test_critic_loop_stops_as_soon_as_the_critic_approves():
    planner, researcher, writer, critic = research_models([{"ok": False, "feedback": "출처"}, {"ok": True}])
    out = team.build_graph(planner, researcher, writer, critic).invoke({"topic": "t", "findings": [], "revisions": 0})
    assert out["revisions"] == 2 and out["critique"]["ok"] is True


# ---------------------------------------------------------------- 06 observability

def test_trace_table_attributes_tokens_and_cost_to_the_agent_that_spent_them():
    planner = scripted_as("qwen4-max", [with_usage(AIMessage("1. 효과는?", additional_kwargs={"reasoning_content": "r"}), 100, 1000)])

    def researcher(msgs):
        if any(isinstance(m, ToolMessage) for m in msgs):
            return with_usage("근거 있음", 600, 50)
        return with_usage(tool_call_message("search_docs", {"query": "효과"}, "s1"), 200, 20)

    writer = scripted_as("qwen3.7-plus", [with_usage("보고서 (출처: 02_effects.md)", 900, 300)])
    critic = ScriptedChatModel(responses=[{"ok": True}]).with_structured_output(team.Critique)
    out, trace = obs.run_with_trace(planner, scripted_as("qwen3.8-flash", [researcher], repeat_last=True), writer, critic)
    rows = {r.node: r for r in trace.rows}
    assert set(rows) == {"planner", "researcher", "writer"} and [r.node for r in trace.rows].count("researcher") == 2
    assert rows["planner"].cost == pytest.approx(cost_usd("qwen4-max", 100, 1000))
    assert trace.total_cost == pytest.approx(sum(trace.by_node().values()))
    assert max(trace.by_node(), key=trace.by_node().get) == "planner"  # thinking tokens are billed as output
    assert "total" in trace.table() and out["report"].startswith("보고서")


# ---------------------------------------------------------------- 07 guards

ASK = {"messages": [("user", "보고서를 써 주세요.")]}
ECHO = {"researcher": lambda msgs: "조사했습니다.", "writer": lambda msgs: "초안입니다."}


def test_repeated_delegation_is_cut_off():
    out = guards.build_guarded(guards.scripted_router("researcher"), ECHO, max_repeat=2).invoke(ASK)
    assert out["stop_reason"] == "delegation_loop" and out["trail"] == ["researcher", "researcher"]


def test_hop_limit_applies_even_when_the_agents_alternate():
    out = guards.build_guarded(guards.scripted_router("researcher", "writer"), ECHO, max_hops=3).invoke(ASK)
    assert out["stop_reason"] == "max_hops" and out["hops"] == 3


def test_hallucinated_agent_name_gets_one_correction_then_a_stop():
    fixed = guards.build_guarded(guards.scripted_router("data_scientist", "writer", "FINISH"), ECHO).invoke(ASK)
    assert fixed["stop_reason"] == "finished" and fixed["trail"] == ["writer"]
    router = ScriptedChatModel(responses=[{"next": "ghost"}], repeat_last=True)
    seen = router.with_structured_output(guards.Decision)
    gave_up = guards.build_guarded(seen, ECHO).invoke(ASK)
    assert gave_up["stop_reason"] == "unknown_agent" and len(router.calls) == 2
    assert "없는 담당자" in router.calls[1][-1].content  # the second try told the router what went wrong


def test_budget_cap_stops_before_the_next_paid_call():
    trace = UsageTrace()
    pricey = scripted_as("qwen4-max", [with_usage("긴 답변", 1_000, 2_000)], repeat_last=True)  # $0.0105 per call
    workers = {"researcher": lambda msgs: pricey.invoke(msgs).content, "writer": lambda msgs: pricey.invoke(msgs).content}
    out = guards.build_guarded(guards.scripted_router("researcher", "writer"), workers, budget_usd=0.02, trace=trace).invoke(ASK, {"callbacks": [trace]})
    assert out["stop_reason"] == "budget" and len(trace.rows) == 2 and trace.total_cost == pytest.approx(0.021)


class HostileRouter:
    """Every router call is itself paid ($0.0105) and the names it returns follow a script; counts what happens after the cap is spent."""

    def __init__(self, *names: str) -> None:
        self.names, self.calls = names, 0
        self.model = scripted_as("qwen4-max", [with_usage("라우팅", 1_000, 2_000)], repeat_last=True)

    def invoke(self, messages):
        self.model.invoke(messages)  # paid call, recorded by the UsageTrace callback
        self.calls += 1
        return guards.Decision(next=self.names[min(self.calls, len(self.names)) - 1])


def run_hostile(*names: str, budget: float = 0.01):
    trace, router, worker_calls = UsageTrace(), HostileRouter(*names), []
    workers = {n: (lambda msgs, n=n: worker_calls.append(n) or "done") for n in ("researcher", "writer")}
    out = guards.build_guarded(router, workers, budget_usd=budget, trace=trace).invoke(ASK, {"callbacks": [trace]})
    return out, router, worker_calls, trace


@pytest.mark.parametrize("budget", [0, 0.0, 0.02])
def test_a_budget_without_a_trace_is_a_construction_error_not_a_silently_disabled_cap(budget):
    router, worker_calls = HostileRouter("researcher"), []
    workers = {"researcher": lambda msgs: worker_calls.append("researcher") or "done"}
    with pytest.raises(ValueError, match="trace"):
        guards.build_guarded(router, workers, budget_usd=budget, trace=None)
    with pytest.raises(ValueError, match="trace"):
        guards.build_guarded(router, workers, budget_usd=budget)
    assert router.calls == 0 and worker_calls == []


def test_the_cap_still_works_when_the_caller_forgets_to_pass_the_trace_as_a_callback():
    trace = UsageTrace()
    pricey = scripted_as("qwen4-max", [with_usage("긴 답변", 1_000, 2_000)], repeat_last=True)
    workers = {"researcher": lambda msgs: pricey.invoke(msgs).content, "writer": lambda msgs: pricey.invoke(msgs).content}
    out = guards.build_guarded(guards.scripted_router("researcher", "writer"), workers, budget_usd=0.02, trace=trace).invoke(ASK)
    assert out["stop_reason"] == "budget" and len(trace.rows) == 2 and trace.total_cost == pytest.approx(0.021)


def test_budget_is_checked_before_a_router_retry():
    out, router, worker_calls, trace = run_hostile("ghost")  # the first router call spends the whole $0.01 cap and names nobody
    assert out["stop_reason"] == "budget" and router.calls == 1 and worker_calls == [] and len(trace.rows) == 1


def test_budget_is_checked_before_a_worker_runs_even_when_the_router_just_spent_it():
    out, router, worker_calls, trace = run_hostile("researcher", "writer")  # a valid name, but the routing call used the cap up
    assert out["stop_reason"] == "budget" and router.calls == 1 and worker_calls == [] and len(trace.rows) == 1


def test_a_budget_with_room_left_still_lets_router_and_worker_run():
    out, router, worker_calls, _ = run_hostile("researcher", "FINISH", budget=1.0)
    assert out["stop_reason"] == "finished" and router.calls == 2 and worker_calls == ["researcher"]


# ---------------------------------------------------------------- wire level: real ChatQwen, fake server

def test_wire_researcher_agent_sends_search_docs_and_replays_the_tool_message():
    def server(body):
        if any(m["role"] == "tool" for m in body["messages"]):
            return {"content": "가동률은 82%로 올랐습니다."}
        return {"tool_calls": [{"name": "search_docs", "arguments": {"query": "도입 효과"}}]}

    llm, fake = fake_llm(server, role="cheap")
    planner = ScriptedChatModel(responses=["1. 도입 효과는 어떤가요?"])
    out = team.build_graph(planner, llm, ScriptedChatModel(responses=["보고서 (출처: 02_effects.md)"]),
                           ScriptedChatModel(responses=[{"ok": True}]).with_structured_output(team.Critique)).invoke({"topic": "t", "findings": [], "revisions": 0})
    first, second = fake.chat_bodies()
    assert first["model"] == "qwen3.8-flash" and first["tools"][0]["function"]["name"] == "search_docs" and first["enable_thinking"] is False
    assert [m["role"] for m in second["messages"]][-2:] == ["assistant", "tool"] and "02_effects.md" in second["messages"][-1]["content"]
    assert "02_effects.md" in out["findings"][0]["sources"]


def test_wire_planner_uses_thinking_and_workers_do_not():
    fake = FakeDashScope(responder=lambda b: {"content": "1. 도입 효과는?", "reasoning": "생각중"} if b.get("enable_thinking") else {"content": "OK"})
    c, ac = fake.clients()
    from ch0809_helpers import SETTINGS
    from qwenlab.models import get_chat_model

    planner = get_chat_model("reasoning", thinking=True, thinking_budget=2048, settings=SETTINGS, http_client=c, http_async_client=ac)
    worker = get_chat_model("cheap", settings=SETTINGS, http_client=c, http_async_client=ac)
    planner.invoke("계획")
    worker.invoke("조사")
    a, b = fake.chat_bodies()
    assert (a["model"], a["enable_thinking"], a["stream"]) == ("qwen4-max", True, True)
    assert (b["model"], b["enable_thinking"], b["stream"]) == ("qwen3.8-flash", False, False)
