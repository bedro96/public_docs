"""Chapter 08 (part 1): hello graph, state design, ReAct from scratch, create_agent, thinking nodes. Scripted models, no network."""
import pytest
from ch0809_helpers import load_script
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import ValidationError
from qwenlab.fakes import ScriptedChatModel, tool_call_message

hello = load_script("ch08_langgraph/01_hello_graph.py")
state_design = load_script("ch08_langgraph/02_state_design.py")
react = load_script("ch08_langgraph/03_react_from_scratch.py")
agent04 = load_script("ch08_langgraph/04_create_agent.py")
thinking = load_script("ch08_langgraph/05_thinking_nodes.py")

ASK = "서울과 부산의 기온을 알려 주고 두 기온의 합도 계산해 주세요."


def two_temperature_calls() -> AIMessage:
    calls = [{"name": "get_temperature", "args": {"city": c}, "id": f"c{i}", "type": "tool_call"} for i, c in enumerate(["서울", "부산"])]
    return AIMessage(content="", tool_calls=calls)


def weather_script():
    return [two_temperature_calls(), tool_call_message("add", {"a": 3, "b": 8}, "c9"), "서울은 3도, 부산은 8도이며 합은 11입니다."]


# ---------------------------------------------------------------- 01 hello graph

def test_hello_graph_runs_nodes_in_order_and_streams_one_update_per_superstep():
    app = hello.build_graph(ScriptedChatModel(responses=["상태는 그래프가 들고 다니는 데이터입니다."]))
    updates = list(app.stream({"question": "상태란?"}, stream_mode="updates"))
    assert [list(u) for u in updates] == [["ask"], ["decorate"]]
    assert updates[1]["decorate"]["answer"] == "[답변] 상태는 그래프가 들고 다니는 데이터입니다."


def test_hello_graph_diagrams_show_every_node_and_edge():
    app = hello.build_graph(ScriptedChatModel(responses=["x"]))
    mermaid = app.get_graph().draw_mermaid()
    assert "graph TD" in mermaid and "ask" in mermaid and "decorate" in mermaid
    dot = hello.to_dot(app)
    assert '"__start__" -> "ask"' in dot and '"ask" -> "decorate"' in dot and dot.rstrip().endswith("}")


# ---------------------------------------------------------------- 02 state design

def test_reducers_merge_parallel_writes_and_output_schema_hides_internal_keys():
    out = state_design.build_graph().invoke({"messages": [("user", "안녕")], "draft": "초안"})
    assert sorted(out) == ["facts", "messages", "tags"]
    assert out["facts"] == {"city": "서울", "weather": "맑음"}
    assert out["tags"] == ["a", "공통", "b"]
    assert "a 의 메모" in out["messages"][-1].content  # the private-input node only saw `scratch`


def test_custom_reducers_are_plain_functions():
    assert state_design.merge_facts({"a": 1}, {"b": 2}) == {"a": 1, "b": 2}
    assert state_design.merge_facts(None, {"b": 2}) == {"b": 2}
    assert state_design.keep_unique(["x", "y"], ["y", "z"]) == ["x", "y", "z"]


def test_pydantic_state_validates_input_and_node_updates():
    app = state_design.build_pydantic_graph()
    assert app.invoke({"title": "로그인 오류", "priority": 4})["priority"] == 5
    with pytest.raises(ValidationError):
        app.invoke({"title": "x", "priority": 9})


# ---------------------------------------------------------------- 03 ReAct from scratch

def test_react_agent_runs_parallel_tool_calls_then_answers():
    llm = ScriptedChatModel(responses=weather_script())
    result = react.build_agent(llm).invoke({"messages": [("user", ASK)]})
    kinds = [m.type for m in result["messages"]]
    assert kinds == ["human", "ai", "tool", "tool", "ai", "tool", "ai"]
    assert [m.status for m in result["messages"] if isinstance(m, ToolMessage)] == ["success"] * 3
    assert result["steps"] == 3 and result["messages"][-1].content.endswith("합은 11입니다.")


def test_react_agent_feeds_tool_errors_back_as_error_tool_messages():
    llm = ScriptedChatModel(responses=[tool_call_message("get_temperature", {"city": "평양"}, "e1"), "평양은 지원하지 않는 도시입니다."])
    result = react.build_agent(llm).invoke({"messages": [("user", "평양 기온?")]})
    tool_msg = next(m for m in result["messages"] if isinstance(m, ToolMessage))
    assert tool_msg.status == "error" and "ValueError" in tool_msg.content and "평양" in tool_msg.content
    assert "평양" in llm.calls[1][-1].content  # the model saw the error text on its second call


def test_react_agent_stops_at_max_steps_and_leaves_no_orphan_tool_calls():
    llm = ScriptedChatModel(responses=[lambda msgs: tool_call_message("add", {"a": 1, "b": 1}, f"l{len(msgs)}")], repeat_last=True)
    result = react.build_agent(llm, max_steps=3).invoke({"messages": [("user", "끝없이 계산해 주세요.")]})
    assert result["steps"] == 3 and len(llm.calls) == 3
    assert "한도" in result["messages"][-1].content
    answered = {m.tool_call_id for m in result["messages"] if isinstance(m, ToolMessage)}
    asked = {c["id"] for m in result["messages"] if isinstance(m, AIMessage) for c in m.tool_calls}
    assert asked == answered  # every tool_call has a ToolMessage, so the history is valid for the next API call


def test_react_describe_formats_every_message_kind():
    assert react.describe(tool_call_message("add", {"a": 1, "b": 2}, "x")).startswith("ai: add(")
    assert react.describe(ToolMessage("3", tool_call_id="x", status="error")) == "tool[error] 3"


# ---------------------------------------------------------------- 04 create_agent

def test_create_agent_gives_the_same_loop_as_the_hand_built_graph():
    llm = ScriptedChatModel(responses=weather_script())
    agent = agent04.build_agent(llm)
    assert {"model", "tools"} <= set(agent.get_graph().nodes)
    result = agent.invoke({"messages": [("user", ASK)]})
    assert [m.type for m in result["messages"]] == ["human", "ai", "tool", "tool", "ai", "tool", "ai"]
    assert result["messages"][-1].content.endswith("합은 11입니다.")


def test_create_agent_middleware_turns_tool_exceptions_into_messages():
    llm = ScriptedChatModel(responses=[tool_call_message("get_temperature", {"city": "평양"}, "e1"), "지원하지 않는 도시입니다."])
    result = agent04.build_agent(llm).invoke({"messages": [("user", "평양 기온?")]})
    tool_msg = next(m for m in result["messages"] if isinstance(m, ToolMessage))
    assert tool_msg.status == "error" and "ValueError" in tool_msg.content


def test_create_agent_model_call_limit_ends_the_run_politely():
    llm = ScriptedChatModel(responses=[lambda msgs: tool_call_message("add", {"a": 1, "b": 1}, f"l{len(msgs)}")], repeat_last=True)
    result = agent04.build_agent(llm, max_model_calls=3).invoke({"messages": [("user", "끝없이 계산해 주세요.")]})
    assert len(llm.calls) == 3
    assert "limit" in result["messages"][-1].content.lower()


# ---------------------------------------------------------------- 05 thinking nodes

def thinking_models():
    planner = ScriptedChatModel(responses=[AIMessage("1) 단가 조회 2) 곱셈", additional_kwargs={"reasoning_content": "먼저 단가를 알아야 한다..."})])
    actor = ScriptedChatModel(responses=[
        AIMessage("", tool_calls=[{"name": "get_unit_price", "args": {"item": "노트북"}, "id": "a", "type": "tool_call"}],
                  additional_kwargs={"reasoning_content": "도구가 필요하다"}),
        "단가를 확인했습니다.",
    ])
    formatter = ScriptedChatModel(responses=[{"lines": ["노트북 3대 4,350,000원"], "total_krw": 4350000}]).with_structured_output(thinking.Quote)
    return planner, actor, formatter


def test_reasoning_is_stored_beside_the_messages_and_never_inside_them():
    planner, actor, formatter = thinking_models()
    out = thinking.build_graph(planner, actor, formatter).invoke({"messages": [("user", "노트북 3대 견적")]})
    assert out["reasoning_log"] == ["먼저 단가를 알아야 한다..."]
    assert out["plan"].startswith("1)")
    assert not any("reasoning_content" in m.additional_kwargs for m in out["messages"])
    assert out["quote"] == {"lines": ["노트북 3대 4,350,000원"], "total_krw": 4350000}


def test_actor_prompt_contains_the_plan_but_not_the_reasoning():
    planner, actor, formatter = thinking_models()
    thinking.build_graph(planner, actor, formatter).invoke({"messages": [("user", "노트북 3대 견적")]})
    system_text = actor.calls[0][0].content
    assert "1) 단가 조회" in system_text and "먼저 단가를" not in system_text
    assert all("reasoning_content" not in m.additional_kwargs for call in actor.calls for m in call)


def test_strip_reasoning_only_removes_that_key():
    msg = AIMessage("답", additional_kwargs={"reasoning_content": "비밀", "refusal": None})
    assert thinking.strip_reasoning(msg).additional_kwargs == {"refusal": None}
