"""Chapter 04, part 2: tools, create_agent and middleware (wire level with FakeDashScope, logic level with ScriptedChatModel)."""
import json

import pytest
from langchain.agents import create_agent
from langchain_core.messages import AIMessage

from ch0304_helpers import fake_llm, load_script
from qwenlab.fakes import ScriptedChatModel, tool_call_message

agent_mod = load_script("ch04_langchain/04_tools_and_agent.py")
mw = load_script("ch04_langchain/05_agent_middleware.py")


def calls(*steps):
    """A responder that plays `steps` one request at a time (each step is a responder dict)."""
    it = iter(steps)
    return lambda body: next(it)


def call(name, **args):
    return {"tool_calls": [{"name": name, "arguments": args}]}


# ---------- 04: tools and create_agent ----------
def test_tool_schema_carries_docstring_and_argument_rules_to_the_model():
    llm, fake = fake_llm(lambda b: {"content": "x"}, thinking=False)
    llm.bind_tools(agent_mod.TOOLS).invoke("q")
    spec = {t["function"]["name"]: t["function"] for t in fake.chat_bodies()[0]["tools"]}
    assert "호출하지 말고 먼저 물어보세요" in spec["lookup_order"]["description"]
    order_id = spec["lookup_order"]["parameters"]["properties"]["order_id"]
    assert order_id["pattern"] == r"^A\d{6}$" and "A123456" in order_id["description"]


def test_agent_calls_a_tool_then_returns_a_structured_answer():
    llm, fake = fake_llm(calls(
        call("lookup_order", order_id="A123456"),
        call("Answer", answer="무선 이어폰은 배송 중이며 3월 18일에 도착합니다.", needs_human=False),
    ))
    result = agent_mod.run(agent_mod.build_agent(llm), "A123456 어디쯤 왔나요?")
    assert result == agent_mod.Answer(answer="무선 이어폰은 배송 중이며 3월 18일에 도착합니다.", needs_human=False)
    first, second = fake.chat_bodies()
    assert first["messages"][0]["role"] == "system" and "추측하지 않습니다" in first["messages"][0]["content"]
    assert [t["function"]["name"] for t in first["tools"]] == ["lookup_order", "refund_policy", "Answer"]
    assert (first["tool_choice"], second["tool_choice"]) == ("auto", "auto")  # ChatQwen downgrades the forced choice
    assert second["messages"][-1] == {"role": "tool", "content": "무선 이어폰: 배송중, 도착 예정 2026-03-18", "tool_call_id": second["messages"][-1]["tool_call_id"]}


def test_plain_text_reply_leaves_structured_response_empty_and_run_degrades_safely():
    llm, _ = fake_llm(calls({"content": "죄송하지만 잘 모르겠습니다."}))
    out = agent_mod.build_agent(llm).invoke({"messages": [("user", "안녕")]})
    assert out["structured_response"] is None  # no exception: the caller must check
    result = agent_mod.run(agent_mod.build_agent(fake_llm(calls({"content": "직접 답변"}))[0]), "안녕")
    assert result == agent_mod.Answer(answer="직접 답변", needs_human=True)


def test_a_failing_tool_raises_out_of_invoke_without_middleware():
    llm, _ = fake_llm(calls(call("lookup_order", order_id="A999999")))
    with pytest.raises(ValueError, match="찾을 수 없습니다"):
        agent_mod.build_agent(llm).invoke({"messages": [("user", "A999999 는요?")]})


def test_thinking_agent_streams_and_does_not_echo_reasoning_back():
    llm, fake = fake_llm(calls(
        {"reasoning": "먼저주문조회", **call("refund_policy", topic="환불")},
        call("Answer", answer="7일 이내 환불됩니다.", needs_human=False),
    ), thinking=True)
    result = agent_mod.run(agent_mod.build_agent(llm), "환불 규정은?")
    assert result.answer == "7일 이내 환불됩니다."
    first, second = fake.chat_bodies()
    assert first["enable_thinking"] is True and first["stream"] is True and second["stream"] is True
    echoed = [m for m in second["messages"] if m["role"] == "assistant"]
    assert echoed and all("reasoning_content" not in m for m in echoed)  # pitfall: multi-turn reasoning is not sent back


# ---------- 05: middleware ----------
def test_tool_error_middleware_lets_the_model_recover():
    llm, fake = fake_llm(calls(call("check_stock", item="선풍기"), {"content": "선풍기는 취급하지 않는 상품입니다."}))
    agent = mw.build_guarded_agent(llm)
    out = agent.invoke({"messages": [("user", "선풍기 재고는요?")]})
    tool_msg = next(m for m in out["messages"] if m.type == "tool")
    assert tool_msg.status == "error" and "KeyError" in tool_msg.content and "알 수 없는 상품" in tool_msg.content
    assert out["messages"][-1].content == "선풍기는 취급하지 않는 상품입니다."
    assert fake.chat_bodies()[1]["messages"][-1]["role"] == "tool"


def test_dynamic_prompt_puts_request_context_in_the_system_message():
    llm, fake = fake_llm(lambda b: {"content": "안녕하세요."})
    mw.build_guarded_agent(llm).invoke({"messages": [("user", "hi")]}, context="VIP")
    system = fake.chat_bodies()[0]["messages"][0]
    assert system["role"] == "system" and system["content"].endswith("고객 등급: VIP") and "존댓말" in system["content"]


def test_model_call_limit_ends_a_runaway_loop():
    llm, fake = fake_llm(lambda b: call("check_stock", item="무선 이어폰"))
    out = mw.build_guarded_agent(llm, max_model_calls=3, max_tool_calls=10).invoke({"messages": [("user", "재고")]})
    assert len(fake.chat_bodies()) == 3 and out["messages"][-1].type == "ai"
    assert "limit" in out["messages"][-1].content.lower()


def test_tool_call_limit_turns_extra_calls_into_error_messages():
    two = {"tool_calls": [{"name": "check_stock", "arguments": {"item": "무선 이어폰"}}, {"name": "check_stock", "arguments": {"item": "노트북 파우치"}}]}
    llm, _ = fake_llm(calls(two, {"content": "하나만 확인했습니다."}))
    out = mw.build_guarded_agent(llm, max_tool_calls=1).invoke({"messages": [("user", "둘 다 재고")]})
    tool_msgs = [m for m in out["messages"] if m.type == "tool"]
    assert sorted(m.status for m in tool_msgs) == ["error", "success"]
    assert any("limit exceeded" in m.content and m.status == "error" for m in tool_msgs)  # the model is told, the tool is not run
    assert not any("노트북 파우치" in m.content for m in tool_msgs)


def test_summarization_replaces_old_turns_with_a_korean_summary():
    summarizer = ScriptedChatModel(responses=["고객은 A123456 주문의 배송을 문의했고 아직 해결되지 않았습니다."])
    main = ScriptedChatModel(responses=["네, 확인하겠습니다."])
    history = [("user", f"질문 {i}") if i % 2 == 0 else ("ai", f"답변 {i}") for i in range(7)]
    mw.build_summarizing_agent(main, summarizer).invoke({"messages": history + [("user", "그래서 어떻게 되었나요?")]})
    assert len(summarizer.calls) == 1 and "한국어로" in summarizer.calls[0][0].content
    seen = main.calls[0]
    assert len(seen) <= 5 and any("A123456" in str(m.content) for m in seen)  # system + summary + the last messages
    assert seen[-1].content == "그래서 어떻게 되었나요?"


def refund_model():
    return ScriptedChatModel(responses=[tool_call_message("issue_refund", {"order_id": "A123456", "amount_krw": 39000}), "처리를 마쳤습니다."])


def test_human_approval_runs_the_tool_only_after_approve():
    asked = []
    agent = mw.build_approval_agent(refund_model())
    out = mw.run_with_approval(agent, "환불해 주세요", approve=lambda r: asked.append(r) or True)
    assert asked[0]["name"] == "issue_refund" and asked[0]["args"] == {"order_id": "A123456", "amount_krw": 39000}
    tool_msg = next(m for m in out["messages"] if m.type == "tool")
    assert tool_msg.content == "A123456 주문 39,000원 환불 완료" and out["messages"][-1].content == "처리를 마쳤습니다."


def test_human_rejection_never_executes_the_tool():
    out = mw.run_with_approval(mw.build_approval_agent(refund_model()), "환불해 주세요", approve=lambda r: False)
    tool_msg = next(m for m in out["messages"] if m.type == "tool")
    assert "거절" in tool_msg.content and "환불 완료" not in tool_msg.content


def test_approval_cannot_resume_without_a_checkpointer():
    from langchain.agents.middleware import HumanInTheLoopMiddleware
    from langgraph.types import Command

    agent = create_agent(refund_model(), [mw.issue_refund], middleware=[HumanInTheLoopMiddleware(interrupt_on={"issue_refund": True})])
    assert "__interrupt__" in agent.invoke({"messages": [("user", "환불")]})  # pausing works, so nothing warns you...
    with pytest.raises(RuntimeError, match="checkpointer"):  # ...until you try to resume
        agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}))


def test_scripts_without_a_key_print_a_hint(capsys):
    for module in (agent_mod, mw):
        module.main()
        assert "DASHSCOPE_API_KEY" in capsys.readouterr().out
