"""Chapter 08 wire level: the REAL ChatQwen driving the graphs, talking to the fake DashScope server (no network)."""
import json

import httpx
import openai
import pytest
from ch0809_helpers import SETTINGS, fake_llm, llm_on, load_script
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from qwenlab.fakes import FakeDashScope, mock_transport
from qwenlab.models import get_chat_model, get_structured_model

react = load_script("ch08_langgraph/03_react_from_scratch.py")
thinking = load_script("ch08_langgraph/05_thinking_nodes.py")


def weather_server(body: dict) -> dict:
    if any(m["role"] == "tool" for m in body["messages"]):
        return {"content": "서울은 3도입니다."}
    return {"tool_calls": [{"name": "get_temperature", "arguments": {"city": "서울"}}]}


def test_tool_loop_sends_tools_then_returns_the_tool_message_on_the_second_request():
    llm, fake = fake_llm(weather_server)
    result = react.build_agent(llm).invoke({"messages": [("user", "서울 기온은?")]})
    first, second = fake.chat_bodies()
    assert [t["function"]["name"] for t in first["tools"]] == ["get_temperature", "add"]
    assert first["model"] == "qwen3.7-plus" and first["messages"][0]["role"] == "system"
    roles = [m["role"] for m in second["messages"]]
    assert roles == ["system", "user", "assistant", "tool"]
    assert second["messages"][2]["tool_calls"][0]["function"]["name"] == "get_temperature"
    assert second["messages"][3]["tool_call_id"] == second["messages"][2]["tool_calls"][0]["id"]
    assert second["messages"][3]["content"] == "서울 현재 기온은 3도입니다."
    assert result["messages"][-1].content == "서울은 3도입니다."


def test_non_thinking_tool_loop_requests_non_streaming_and_parallel_tool_calls():
    llm, fake = fake_llm(weather_server)
    react.build_agent(llm).invoke({"messages": [("user", "서울 기온은?")]})
    body = fake.chat_bodies()[0]
    assert body["enable_thinking"] is False and body["stream"] is False
    assert body["parallel_tool_calls"] is True


def test_tool_errors_travel_to_the_model_as_a_tool_message_with_the_error_text():
    def server(body):
        if any(m["role"] == "tool" for m in body["messages"]):
            return {"content": "평양은 지원하지 않습니다."}
        return {"tool_calls": [{"name": "get_temperature", "arguments": {"city": "평양"}}]}

    llm, fake = fake_llm(server)
    result = react.build_agent(llm).invoke({"messages": [("user", "평양 기온?")]})
    sent = fake.chat_bodies()[1]["messages"][-1]
    assert sent["role"] == "tool" and "ValueError" in sent["content"]
    assert any(isinstance(m, ToolMessage) and m.status == "error" for m in result["messages"])


def test_thinking_planner_streams_and_exposes_reasoning_content():
    llm, fake = fake_llm(lambda b: {"content": "1) 단가 조회", "reasoning": "먼저단가부터"}, role="reasoning", thinking=True, thinking_budget=2048)
    reply = llm.invoke("견적 계획을 세워 주세요.")
    body = fake.chat_bodies()[0]
    assert body["model"] == "qwen4-max" and body["stream"] is True and body["enable_thinking"] is True
    assert body["thinking_budget"] == 2048
    assert reply.content.strip() == "1) 단가 조회"
    assert "단가" in reply.additional_kwargs["reasoning_content"]


def test_chatqwen_does_not_resend_reasoning_content_so_keeping_it_is_an_explicit_choice():
    llm, fake = fake_llm(lambda b: {"content": "ok"}, role="reasoning", thinking=True, thinking_budget=2048)
    history = [HumanMessage("계획"), AIMessage("1) 단가 조회", additional_kwargs={"reasoning_content": "먼저단가부터"}), HumanMessage("계속")]
    llm.invoke(history)
    sent = fake.chat_bodies()[0]["messages"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"] and "reasoning_content" not in json.dumps(sent, ensure_ascii=False)


def thinking_aware_server(inner: FakeDashScope):
    """Doc-based simulation (chapter 03/08): Model Studio rejects an object/required tool_choice while thinking is on.
    FakeDashScope does not enforce this rule itself, so the test adds it; it is NOT a recording of the live service."""
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if body.get("enable_thinking") and isinstance(body.get("tool_choice"), dict):
            return httpx.Response(400, json={"error": {"code": "invalid_parameter_error", "type": "invalid_parameter_error", "param": None,
                                                         "message": "The tool_choice parameter does not support being set to required or object in thinking mode"}})
        return inner(request)
    return handler


def test_forced_tool_choice_with_thinking_is_rejected_but_auto_works():
    inner = FakeDashScope(responder=lambda b: {"tool_calls": [{"name": "get_unit_price", "arguments": {"item": "노트북"}}]})
    server = thinking_aware_server(inner)

    forced = llm_on(server, "reasoning", thinking=True, max_retries=0).bind_tools([thinking.get_unit_price], tool_choice="get_unit_price")
    with pytest.raises(openai.BadRequestError, match="thinking mode"):
        forced.invoke("노트북 단가는?")
    assert inner.chat_bodies() == []  # the request never reached the model

    auto = llm_on(server, "reasoning", thinking=True).bind_tools([thinking.get_unit_price], tool_choice="auto")
    assert auto.invoke("노트북 단가는?").tool_calls[0]["name"] == "get_unit_price"
    assert inner.chat_bodies()[0]["tool_choice"] == "auto"


def test_forced_tool_choice_is_fine_when_thinking_is_off():
    inner = FakeDashScope(responder=lambda b: {"tool_calls": [{"name": "get_unit_price", "arguments": {"item": "노트북"}}]})
    llm = llm_on(thinking_aware_server(inner), "cheap").bind_tools([thinking.get_unit_price], tool_choice="get_unit_price")
    assert llm.invoke("노트북 단가는?").tool_calls[0]["args"] == {"item": "노트북"}
    body = inner.chat_bodies()[0]
    assert body["enable_thinking"] is False and body["tool_choice"]["function"]["name"] == "get_unit_price"


def test_required_is_silently_downgraded_to_auto_by_chatqwen():
    llm, fake = fake_llm(lambda b: {"content": "ok"})
    llm.bind_tools([thinking.get_unit_price], tool_choice="required").invoke("x")
    assert fake.chat_bodies()[0]["tool_choice"] == "auto"  # you think you forced a call; the wire says otherwise


def test_planner_actor_formatter_graph_on_the_wire():
    def server(body: dict) -> dict:
        tool_choice = body.get("tool_choice")
        if isinstance(tool_choice, dict) and tool_choice["function"]["name"] == "Quote":
            return {"tool_calls": [{"name": "Quote", "arguments": {"lines": ["노트북 3대 4,350,000원"], "total_krw": 4350000}}]}
        if body["enable_thinking"]:
            return {"content": "1) 단가 조회 2) 곱셈", "reasoning": "단가필요"}
        if any(m["role"] == "tool" for m in body["messages"]):
            return {"content": "단가를 확인했습니다."}
        return {"tool_calls": [{"name": "get_unit_price", "arguments": {"item": "노트북"}}]}

    fake = FakeDashScope(responder=server)
    client, aclient = fake.clients()
    kw = dict(settings=SETTINGS, http_client=client, http_async_client=aclient)
    planner = get_chat_model("reasoning", thinking=True, thinking_budget=2048, **kw)
    formatter = get_structured_model(thinking.Quote, "cheap", **kw)
    out = thinking.build_graph(planner, get_chat_model("cheap", **kw), formatter).invoke({"messages": [("user", "노트북 3대 견적")]})

    bodies = fake.chat_bodies()
    planner_body, actor_body, _, formatter_body = bodies[0], bodies[1], bodies[2], bodies[3]
    assert planner_body["enable_thinking"] is True and "tools" not in planner_body
    assert actor_body["enable_thinking"] is False and actor_body["tool_choice"] == "auto"
    assert formatter_body["enable_thinking"] is False and formatter_body["tool_choice"]["function"]["name"] == "Quote"
    assert out["quote"]["total_krw"] == 4350000 and out["reasoning_log"] == ["단가필요"]
    assert not any("reasoning_content" in json.dumps(m, ensure_ascii=False) for b in bodies[1:] for m in b["messages"])  # never replayed
