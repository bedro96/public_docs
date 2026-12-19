"""Chapter 07, part 3: conversational RAG, the agentic LangGraph, and a smoke run of every numbered script (all offline)."""
import sys

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, HumanMessage

from ch07_helpers import CH07, load_script

import common  # noqa: E402
import generation  # noqa: E402
import hybrid  # noqa: E402
from qwenlab.fakes import FakeEmbeddings, ScriptedChatModel  # noqa: E402

conv = load_script("10_conversational_rag.py")
agent = load_script("11_agentic_rag_graph.py")


@pytest.fixture(scope="module")
def search():
    chunks = common.load_chunks()
    store, bm25 = common.build_store(FakeEmbeddings(dim=256), chunks), hybrid.BM25(chunks)
    calls = []

    def run(query: str) -> list[Document]:
        calls.append(query)
        return hybrid.hybrid_search(store, bm25, query, k=4)
    run.calls = calls
    return run


# ---------- conversational RAG ----------
def test_condense_skips_the_llm_when_there_is_no_history():
    llm = ScriptedChatModel(responses=[])
    assert conv.condense_question(llm, [], "연차는 며칠인가요?") == "연차는 며칠인가요?" and llm.calls == []


def test_condense_sends_only_recent_turns_and_the_rewrite_instruction():
    history = [m for i in range(5) for m in (HumanMessage(f"질문{i}"), AIMessage(f"답{i}"))]
    llm = ScriptedChatModel(responses=["  반차는 연 몇 번까지 쓸 수 있나요?  "])
    out = conv.condense_question(llm, history, "그럼 반차는?", max_turns=2)
    sent = llm.calls[0]
    assert out == "반차는 연 몇 번까지 쓸 수 있나요?"
    assert sent[0].content.startswith("[질문 재작성]") and [m.content for m in sent[1:-1]] == ["질문3", "답3", "질문4", "답4"]
    assert "그럼 반차는?" in sent[-1].content


def test_chat_turn_retrieves_with_the_rewrite_and_keeps_the_original_words_in_history():
    llm = ScriptedChatModel(responses=["반차(4시간) 단위로 쓸 수 있나요?", "연 최대 10회입니다. [01_취업규칙_휴가.md §제3조]"])
    seen = []
    standalone, answer, history = conv.chat_turn(llm, lambda q: (seen.append(q), [])[1], [HumanMessage("연차는?"), AIMessage("15일")], "그럼 반차는?")
    assert seen == [standalone] == ["반차(4시간) 단위로 쓸 수 있나요?"]
    assert [m.content for m in history[-2:]] == ["그럼 반차는?", answer]


# ---------- agentic RAG ----------
def run_graph(search, question, decisions, replies):
    cheap, chat = ScriptedChatModel(responses=decisions), ScriptedChatModel(responses=replies)
    graph = agent.build_graph(search, cheap, chat)
    steps = list(graph.stream({"question": question}, stream_mode="updates"))
    return [n for s in steps for n in s], next(u["answer"] for s in reversed(steps) for u in s.values() if "answer" in u), cheap, chat


Route, Grade, Check = agent.Route, agent.Grade, agent.Check


def test_small_talk_skips_retrieval(search):
    search.calls.clear()
    path, answer, _, _ = run_graph(search, "안녕하세요!", [Route(needs_retrieval=False)], ["안녕하세요!"])
    assert path == ["route", "chitchat"] and answer == "안녕하세요!" and search.calls == []


def test_happy_path_retrieves_once_generates_and_self_checks(search):
    path, answer, cheap, chat = run_graph(search, "연차는 며칠 전에 신청하나요?", [Route(needs_retrieval=True), Grade(relevant=True), Check(grounded=True)], ["3영업일 전입니다."])
    assert path == ["route", "retrieve", "grade", "generate", "self_check"] and answer == "3영업일 전입니다."
    assert len(cheap.calls) == 3 and len(chat.calls) == 1
    assert generation.NOT_FOUND in chat.calls[0][0].content  # the grounded system prompt reached the model


def test_one_failed_grade_triggers_one_rewrite_and_the_rewrite_is_what_gets_searched(search):
    search.calls.clear()
    path, _, _, _ = run_graph(search, "에어컨 필터는?", [Route(needs_retrieval=True), Grade(relevant=False), Grade(relevant=True), Check(grounded=True)],
                              ["공기청정기 필터 교체 주기", "12개월입니다."])
    assert path.count("rewrite") == 1 and path.count("retrieve") == 2
    assert search.calls == ["에어컨 필터는?", "공기청정기 필터 교체 주기"]


def test_no_answer_after_at_most_two_rewrites(search):
    path, answer, cheap, chat = run_graph(search, "작년 영업이익은?", [Route(needs_retrieval=True)] + [Grade(relevant=False)] * 3, ["rw1", "rw2"])
    assert path.count("rewrite") == agent.MAX_REWRITES == 2 and path.count("grade") == 3 and path[-1] == "no_answer"
    assert answer == generation.NOT_FOUND and len(chat.calls) == 2  # no generation call was wasted


def test_ungrounded_answer_is_replaced_by_not_found(search):
    path, answer, _, _ = run_graph(search, "연차는?", [Route(needs_retrieval=True), Grade(relevant=True), Check(grounded=False)], ["지어낸 답"])
    assert path[-2:] == ["self_check", "no_answer"] and answer == generation.NOT_FOUND


def test_graph_has_the_documented_nodes_and_conditional_edges(search):
    graph = agent.build_graph(search, ScriptedChatModel(responses=[]), ScriptedChatModel(responses=[])).get_graph()
    assert set(graph.nodes) == {"__start__", "route", "retrieve", "grade", "rewrite", "generate", "self_check", "chitchat", "no_answer", "__end__"}
    edges = {(e.source, e.target, e.conditional) for e in graph.edges}
    assert {("grade", "generate", True), ("grade", "rewrite", True), ("grade", "no_answer", True), ("rewrite", "retrieve", False)} <= edges
    assert ("self_check", "__end__", True) in edges and ("self_check", "no_answer", True) in edges


# ---------- every script runs ----------
OFFLINE = ["01_rag_vs_long_context.py", "02_load_and_clean.py", "03_chunking_compare.py", "14_production_notes.py"]
NEEDS_BACKEND = ["04_embeddings.py", "05_vector_stores.py", "06_retrievers.py", "07_bm25_hybrid.py", "08_rerank.py", "09_grounded_answer.py",
                 "10_conversational_rag.py", "11_agentic_rag_graph.py", "12_ocr_ingest.py", "13_evaluation.py"]


@pytest.mark.parametrize("name", OFFLINE)
def test_offline_scripts_run_without_a_key(name, capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", [name])
    load_script(name).main()
    assert len(capsys.readouterr().out.splitlines()) >= 4


@pytest.mark.parametrize("name", NEEDS_BACKEND)
def test_backend_scripts_run_with_mock_and_hint_without_a_key(name, capsys, monkeypatch):
    mod = load_script(name)
    monkeypatch.setattr(sys, "argv", [name, "--mock"])
    common.run_main(mod.main)
    mock_out = capsys.readouterr().out
    assert mock_out and "[키 없음" not in mock_out and "Traceback" not in mock_out
    monkeypatch.setattr(sys, "argv", [name])
    common.run_main(mod.main)  # must not raise
    assert "--mock" in capsys.readouterr().out


def test_every_script_stays_within_120_lines():
    for path in CH07.glob("*.py"):
        assert len(path.read_text(encoding="utf-8").splitlines()) <= 120, path.name
