"""Chapter 08 (part 3): streaming modes, reliability policies, functional API."""
import asyncio

import pytest
from ch0809_helpers import fake_llm, load_script
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError, NodeTimeoutError
from langgraph.graph import END, START, StateGraph
from langgraph.types import RetryPolicy
from qwenlab.fakes import ScriptedChatModel

streaming = load_script("ch08_langgraph/10_streaming_modes.py")
reliab = load_script("ch08_langgraph/11_reliability.py")
func = load_script("ch08_langgraph/12_functional_api.py")

INP = {"question": "환불은 얼마나 걸리나요?"}


def answer_llm():
    return ScriptedChatModel(responses=["영업일 기준 3일 이내에 처리됩니다."])


# ---------------------------------------------------------------- 10 streaming

def test_values_streams_full_state_updates_streams_only_the_delta():
    app = streaming.build_graph(answer_llm())
    values = list(app.stream(INP, stream_mode="values"))
    assert [sorted(v) for v in values] == [["question"], ["context", "question"], ["answer", "context", "question"]]
    updates = list(streaming.build_graph(answer_llm()).stream(INP, stream_mode="updates"))
    assert [list(u) for u in updates] == [["retrieve"], ["answer"]]
    assert list(updates[0]["retrieve"]) == ["context"]


def test_custom_mode_carries_whatever_the_node_writes():
    chunks = list(streaming.build_graph(answer_llm()).stream(INP, stream_mode="custom"))
    assert chunks == [{"progress": "문서 검색 중"}, {"progress": "문서 2건 찾음"}]


def test_messages_mode_streams_tokens_tagged_with_the_node_that_produced_them():
    pieces = [(c.content, meta["langgraph_node"]) for c, meta in streaming.build_graph(answer_llm()).stream(INP, stream_mode="messages") if c.content]
    assert {node for _, node in pieces} == {"answer"}
    assert "".join(t for t, _ in pieces) == "영업일 기준 3일 이내에 처리됩니다."
    assert len(pieces) > 1  # token-by-token, not one block


def test_multiple_modes_arrive_as_mode_chunk_pairs_in_one_loop():
    modes = [m for m, _ in streaming.build_graph(answer_llm()).stream(INP, stream_mode=["updates", "messages", "custom"])]
    assert set(modes) == {"updates", "messages", "custom"}
    assert modes.index("custom") < modes.index("updates")  # progress events come before the first node finishes


def test_debug_mode_reports_task_lifecycle():
    types = [e["type"] for e in streaming.build_graph(answer_llm()).stream(INP, stream_mode="debug")]
    assert types == ["task", "task_result", "task", "task_result"]


def test_demo_prints_every_mode(capsys):
    streaming.demo(ScriptedChatModel(responses=["영업일 기준 3일 이내에 처리됩니다."], repeat_last=True))
    out = capsys.readouterr().out
    for label in ("values", "updates", "custom", "messages", "debug"):
        assert label in out


# ---------------------------------------------------------------- 11 reliability

def test_retry_policy_retries_transient_errors_then_succeeds():
    counter = {"calls": 0}
    llm = ScriptedChatModel(responses=["반갑습니다."])
    assert reliab.retry_graph(llm, fail_times=2, counter=counter).invoke({"q": "안녕"})["a"] == "반갑습니다."
    assert counter["calls"] == 3


def test_retry_policy_gives_up_after_max_attempts():
    counter = {"calls": 0}
    with pytest.raises(reliab.Transient):
        reliab.retry_graph(ScriptedChatModel(responses=["x"]), fail_times=99, counter=counter).invoke({"q": "안녕"})
    assert counter["calls"] == 3


def test_cache_policy_skips_the_node_for_an_identical_key():
    counter = {"calls": 0}
    llm = ScriptedChatModel(responses=["첫 답변", "두 번째 답변"])
    app = reliab.cached_graph(llm, counter)
    first = app.invoke({"q": "같은 질문"})
    second = app.invoke({"q": "같은 질문"})
    third = app.invoke({"q": "다른 질문"})
    assert first["a"] == second["a"] == "첫 답변" and third["a"] == "두 번째 답변"
    assert counter["calls"] == 2


def test_async_node_timeout_raises_node_timeout_error():
    with pytest.raises(NodeTimeoutError, match="run timeout"):
        asyncio.run(reliab.timeout_graph(0.05).ainvoke({"q": "?"}))


@pytest.mark.parametrize("policy,attempts", [
    (None, 1),  # a timeout alone never retries
    (RetryPolicy(max_attempts=2, initial_interval=0.01, jitter=False), 2),  # default retry_on matches NodeTimeoutError
    (RetryPolicy(max_attempts=2, initial_interval=0.01, jitter=False, retry_on=ConnectionError), 1),  # narrowed: not retried
], ids=["no_policy", "default_policy", "narrowed_policy"])
def test_a_timed_out_node_is_retried_only_if_it_has_a_retry_policy_that_matches(policy, attempts):
    seen = {"n": 0}

    async def slow(state: reliab.State) -> dict:
        seen["n"] += 1
        await asyncio.sleep(1.0)
        return {"a": "late"}

    g = StateGraph(reliab.State)
    g.add_node("slow", slow, timeout=0.05, **({"retry_policy": policy} if policy else {}))
    g.add_edge(START, "slow")
    g.add_edge("slow", END)
    with pytest.raises(NodeTimeoutError):
        asyncio.run(g.compile().ainvoke({"q": "?"}))
    assert seen["n"] == attempts


def test_error_handler_turns_a_node_failure_into_a_state_update():
    out = reliab.fallback_graph(ScriptedChatModel(responses=["x"])).invoke({"q": "?"})
    assert "ValueError" in out["a"] and out["log"] == ["fallback"]


def test_recursion_limit_stops_a_graph_that_never_ends():
    with pytest.raises(GraphRecursionError, match="Recursion limit of 5"):
        reliab.loop_graph().invoke({"q": "?"}, {"recursion_limit": 5})


# ---------------------------------------------------------------- 12 functional API

DOCS = ["회의록: 예산 승인", "회의록: 일정 지연", "회의록: 신규 채용"]


def test_entrypoint_runs_tasks_in_parallel_and_returns_a_plain_value():
    llm = ScriptedChatModel(responses=[lambda msgs: f"요약[{msgs[-1].content[-5:]}]"], repeat_last=True)
    result = func.build_workflow(llm).invoke(DOCS)
    assert len(llm.calls) == 4  # 3 summaries + 1 merge
    assert result.startswith("요약[")


def test_durable_tasks_are_not_repeated_after_a_crash():
    llm = ScriptedChatModel(responses=[lambda msgs: "요약됨"], repeat_last=True)
    fault = {"crash": True}
    wf = func.build_workflow(llm, InMemorySaver(), fault)
    with pytest.raises(RuntimeError, match="merge"):
        wf.invoke(DOCS, func.CFG)
    assert len(llm.calls) == 3
    assert wf.invoke(None, func.CFG) == "요약됨"
    assert len(llm.calls) == 4  # only merge ran again; the three summaries came from the checkpoint


def test_functional_demo_counts_calls_with_a_real_chatqwen_too(capsys):
    llm, fake = fake_llm(lambda body: {"content": "요약됨"}, role="cheap")  # ChatQwen has no `.calls`: demo() used to raise AttributeError here
    func.demo(llm)
    out = capsys.readouterr().out
    assert "model calls: 4" in out and "summarize calls: 3" in out and "new model calls: 1" in out
    assert len(fake.chat_bodies()) == 4 + 3 + 1
