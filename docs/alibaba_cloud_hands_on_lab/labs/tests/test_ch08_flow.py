"""Chapter 08 (part 2): parallelism with Send, subgraphs, human-in-the-loop, persistence and time travel."""
import sqlite3
import threading
import time
from contextlib import closing

import pytest
from ch0809_helpers import fake_llm, load_script
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command, RetryPolicy
from qwenlab.fakes import ScriptedChatModel, tool_call_message

par = load_script("ch08_langgraph/06_parallel_send.py")
sub = load_script("ch08_langgraph/07_subgraphs.py")
hitl = load_script("ch08_langgraph/08_human_in_the_loop.py")
persist = load_script("ch08_langgraph/09_persistence_timetravel.py")

DOCS = [{"id": f"d{i}", "title": f"문서{i}", "text": f"본문 {i}"} for i in range(1, 6)]


def cfg(thread: str) -> dict:
    return {"configurable": {"thread_id": thread}}


# ---------------------------------------------------------------- 06 Send / parallel

def test_send_creates_one_task_per_document_and_reduce_runs_once():
    cheap = ScriptedChatModel(responses=[lambda msgs: f"요약:{msgs[-1].content}"], repeat_last=True)
    writer = ScriptedChatModel(responses=["이번 주 공지입니다."])
    out = par.build_map_reduce(cheap, writer).invoke({"docs": DOCS, "summaries": []})
    assert len(cheap.calls) == 5 and len(writer.calls) == 1
    assert sorted(s["id"] for s in out["summaries"]) == ["d1", "d2", "d3", "d4", "d5"]  # the reducer kept all five
    assert out["report"] == "이번 주 공지입니다."
    assert "문서3" in writer.calls[0][-1].content


def test_empty_document_list_returns_a_report_without_any_model_call():
    cheap, writer = ScriptedChatModel(responses=["x"], repeat_last=True), ScriptedChatModel(responses=["y"], repeat_last=True)
    out = par.build_map_reduce(cheap, writer).invoke({"docs": [], "summaries": []})
    assert out["report"] == "요약할 문서가 없습니다." and cheap.calls == [] and writer.calls == []  # an empty Send list used to end with no `report` key at all


def test_max_concurrency_is_not_a_rate_limit_but_a_time_based_limiter_is():
    def starts(rate_limiter, n: int = 6):
        stamps = []
        llm, _ = fake_llm(lambda body: stamps.append(time.monotonic()) or {"content": "요약"}, role="cheap", **({"rate_limiter": rate_limiter} if rate_limiter else {}))
        docs = [{"id": f"d{i}", "title": f"문서{i}", "text": f"본문 {i}"} for i in range(n)]
        par.build_map_reduce(llm, ScriptedChatModel(responses=["끝"])).invoke({"docs": docs, "summaries": []}, {"max_concurrency": 3})
        return max(stamps) - min(stamps)

    unlimited, limited = starts(None), starts(par.paced(rpm=600))  # 10 calls per second
    assert limited >= 0.2 > unlimited  # six instant calls under max_concurrency=3 start at once; the limiter spaces them ~0.1s apart


def test_max_concurrency_caps_parallel_model_calls():
    lock, state = threading.Lock(), {"now": 0, "peak": 0}

    def slow(msgs):
        with lock:
            state["now"] += 1
            state["peak"] = max(state["peak"], state["now"])
        time.sleep(0.05)
        with lock:
            state["now"] -= 1
        return "요약"

    cheap = ScriptedChatModel(responses=[slow], repeat_last=True)
    app = par.build_map_reduce(cheap, ScriptedChatModel(responses=["끝"]))
    app.invoke({"docs": DOCS, "summaries": []}, {"max_concurrency": 2})
    assert state["peak"] == 2


def test_summarize_node_retries_only_the_error_it_is_told_to_retry():
    class Boom(Exception):
        pass

    attempts = {"n": 0}

    def flaky(msgs):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise Boom("429")
        return "요약"

    fast = RetryPolicy(max_attempts=3, initial_interval=0.01, jitter=False, retry_on=Boom)
    cheap = ScriptedChatModel(responses=[flaky], repeat_last=True)
    out = par.build_map_reduce(cheap, ScriptedChatModel(responses=["끝"]), retry=fast).invoke({"docs": DOCS[:1], "summaries": []})
    assert attempts["n"] == 3 and out["report"] == "끝"

    attempts["n"] = 0
    other = RetryPolicy(max_attempts=3, initial_interval=0.01, jitter=False, retry_on=KeyError)
    with pytest.raises(Boom):
        par.build_map_reduce(cheap, ScriptedChatModel(responses=["끝"]), retry=other).invoke({"docs": DOCS[:1], "summaries": []})
    assert attempts["n"] == 1  # not in retry_on -> fails immediately


def test_static_parallel_branches_join_before_merge():
    llm = ScriptedChatModel(responses=[lambda msgs: "긍정" if "긍정/부정" in msgs[-1].content else "배송, 속도, 만족"], repeat_last=True)
    out = par.build_branches(llm).invoke({"text": "배송이 빨라서 만족합니다."})
    assert out["merged"] == "긍정 | 배송, 속도, 만족"


# ---------------------------------------------------------------- 07 subgraphs

def test_shared_state_subgraph_revises_a_short_draft_and_wrapper_subgraph_translates():
    llm = ScriptedChatModel(responses=[
        "3일 걸립니다.", "환불은 영업일 기준 3일 이내에 처리되며, 카드사에 따라 더 걸릴 수 있습니다.", "Refunds take three business days.",
    ])
    app = sub.build_graph(llm)
    chunks = list(app.stream({"question": "환불은 얼마나 걸리나요?"}, stream_mode="updates", subgraphs=True))
    where = [(ns[0].split(":")[0] if ns else "parent", list(update)) for ns, update in chunks]
    assert where == [
        ("parent", ["write"]), ("review", ["check"]), ("review", ["revise"]), ("parent", ["review"]),
        ("to_english", ["translate"]), ("parent", ["to_english"]),
    ]


def test_good_draft_skips_revise_and_parent_receives_the_subgraph_result():
    good = "배송은 보통 이틀에서 사흘 정도 걸리며 지역에 따라 달라질 수 있습니다."
    llm = ScriptedChatModel(responses=[good, "Delivery usually takes two to three days."])
    out = sub.build_graph(llm).invoke({"question": "배송은 며칠 걸리나요?"})
    assert out["draft"] == good and out["approved"] is True
    assert out["english"].startswith("Delivery")
    assert len(llm.calls) == 2  # write + translate: revise never ran


# ---------------------------------------------------------------- 08 human in the loop

def refund_call(call_id="r1", order="A-1001", amount=50000):
    return tool_call_message("issue_refund", {"order_id": order, "amount": amount}, call_id)


def test_interrupt_pauses_before_the_risky_tool_and_nothing_ran():
    llm = ScriptedChatModel(responses=[refund_call(), "처리했습니다."])
    app = hitl.build_graph(llm, InMemorySaver())
    first = app.invoke({"messages": [("user", "A-1001 환불")]}, cfg("t1"))
    assert first["__interrupt__"][0].value == {"tool": "issue_refund", "args": {"order_id": "A-1001", "amount": 50000}}
    assert not any(isinstance(m, ToolMessage) for m in first["messages"])
    assert app.get_state(cfg("t1")).next == ("act",)


def test_resume_approve_runs_the_tool_with_the_original_arguments():
    llm = ScriptedChatModel(responses=[refund_call(), "처리했습니다."])
    app = hitl.build_graph(llm, InMemorySaver())
    app.invoke({"messages": [("user", "환불")]}, cfg("t1"))
    done = app.invoke(Command(resume={"type": "approve"}), cfg("t1"))
    tool_msg = next(m for m in done["messages"] if isinstance(m, ToolMessage))
    assert "50,000" in tool_msg.content and tool_msg.status == "success"
    assert done["messages"][-1].content == "처리했습니다."


def test_resume_edit_replaces_arguments_and_reject_returns_an_error_message():
    llm = ScriptedChatModel(responses=[refund_call(), "3만 원 환불했습니다."])
    app = hitl.build_graph(llm, InMemorySaver())
    app.invoke({"messages": [("user", "환불")]}, cfg("edit"))
    done = app.invoke(Command(resume={"type": "edit", "args": {"order_id": "A-1001", "amount": 30000}}), cfg("edit"))
    assert "30,000" in next(m for m in done["messages"] if isinstance(m, ToolMessage)).content

    llm = ScriptedChatModel(responses=[refund_call(), "환불하지 않았습니다."])
    app = hitl.build_graph(llm, InMemorySaver())
    app.invoke({"messages": [("user", "환불")]}, cfg("no"))
    done = app.invoke(Command(resume={"type": "reject"}), cfg("no"))
    rejected = next(m for m in done["messages"] if isinstance(m, ToolMessage))
    assert rejected.status == "error" and "거절" in rejected.content


def test_two_risky_calls_need_two_resumes_and_the_safe_call_waits_with_them():
    calls = [
        {"name": "issue_refund", "args": {"order_id": "A-1", "amount": 1000}, "id": "x1", "type": "tool_call"},
        {"name": "issue_refund", "args": {"order_id": "A-2", "amount": 2000}, "id": "x2", "type": "tool_call"},
        {"name": "lookup_order", "args": {"order_id": "A-3"}, "id": "x3", "type": "tool_call"},
    ]
    llm = ScriptedChatModel(responses=[AIMessage("", tool_calls=calls), "처리했습니다."])
    app = hitl.build_graph(llm, InMemorySaver())
    r = app.invoke({"messages": [("user", "환불")]}, cfg("two"))
    assert r["__interrupt__"][0].value["args"]["order_id"] == "A-1"
    r = app.invoke(Command(resume={"type": "approve"}), cfg("two"))
    assert r["__interrupt__"][0].value["args"]["order_id"] == "A-2"
    r = app.invoke(Command(resume={"type": "reject"}), cfg("two"))
    tools = [m for m in r["messages"] if isinstance(m, ToolMessage)]
    assert [(m.tool_call_id, m.status) for m in tools] == [("x1", "success"), ("x2", "error"), ("x3", "success")]


def test_resume_without_a_checkpointer_fails_loudly():
    llm = ScriptedChatModel(responses=[refund_call()])
    app = hitl.build_graph(llm, None)
    app.invoke({"messages": [("user", "환불")]}, cfg("x"))
    with pytest.raises(RuntimeError, match="checkpointer"):
        app.invoke(Command(resume={"type": "approve"}), cfg("x"))


# ---------------------------------------------------------------- 09 persistence / time travel

def llm09():
    return ScriptedChatModel(responses=["1. 배경 2. 현황 3. 계획", "초안: 배경과 계획을 정리합니다.", "초안(포크): 위험과 일정 중심입니다."])


def test_crash_then_resume_in_a_new_connection_does_not_repeat_finished_nodes(tmp_path):
    llm = llm09()
    result = persist.crash_and_recover(llm, tmp_path / "cp.sqlite")
    assert result["final"] == "초안: 배경과 계획을 정리합니다. (검수 완료)"
    assert len(llm.calls) == 2  # outline + draft ran once each, in the first "process"


def test_crash_recovery_counts_calls_with_a_real_chatqwen_too(tmp_path, capsys):
    llm, fake = fake_llm(lambda body: {"content": "초안"}, role="cheap")  # ChatQwen has no `.calls`: the script used to raise AttributeError here
    result = persist.crash_and_recover(llm, tmp_path / "cp.sqlite")
    out = capsys.readouterr().out
    assert result["final"] == "초안 (검수 완료)" and len(fake.chat_bodies()) == 2
    assert "llm calls so far: 2" in out and "llm calls: 2" in out  # the resumed run paid for nothing again


def test_history_lists_every_step_and_a_fork_leaves_the_original_branch_alone(tmp_path):
    llm = llm09()
    db = tmp_path / "cp.sqlite"
    persist.crash_and_recover(llm, db)
    persist.time_travel(llm, db)
    with closing(sqlite3.connect(db, check_same_thread=False)) as conn:
        app = persist.build_graph(llm, persist.SqliteSaver(conn), {})
        history = list(app.get_state_history(persist.CFG))
        finals = [s.values.get("final") for s in history if s.values.get("final")]
    assert "초안: 배경과 계획을 정리합니다. (검수 완료)" in finals and "초안(포크): 위험과 일정 중심입니다. (검수 완료)" in finals
    assert len(history) == 8  # 5 original checkpoints + 3 from the fork
    assert len(llm.calls) == 3  # the fork re-ran draft only; outline was not paid for again


def test_without_a_checkpointer_there_is_nothing_to_resume():
    app = persist.build_graph(llm09(), None, {})
    with pytest.raises(ValueError):
        app.get_state(persist.CFG)
