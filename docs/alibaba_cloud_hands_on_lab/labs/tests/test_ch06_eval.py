"""Chapter 06 tests, part 4: the offline recall evaluation (step 9). FakeEmbeddings = a word-overlap baseline, not Qwen."""
import importlib.util
import sys
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from qwenlab.fakes import FakeEmbeddings, ScriptedChatModel

CH06 = Path(__file__).resolve().parents[1] / "ch06_memory"
sys.path.insert(0, str(CH06))
import memory_core as mc  # noqa: E402
import memory_graph as mg  # noqa: E402

spec = importlib.util.spec_from_file_location("ch06_10_recall_eval", CH06 / "10_recall_eval.py")
ev = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = ev
spec.loader.exec_module(ev)

CASES = ev.load_cases()


def store_for(cases=CASES):
    return ev.build_store(cases, FakeEmbeddings(256), 256)


def test_dataset_has_three_users_with_five_facts_and_five_questions_each():
    assert [c["user"] for c in CASES] == ["minsu", "jieun", "taeho"]
    for c in CASES:
        keys = {f["key"] for f in c["facts"]}
        assert len(c["facts"]) == 5 and len(c["questions"]) == 5 and {q["expect"] for q in c["questions"]} == keys


def test_baseline_numbers_with_fake_embeddings_are_stable_and_leak_free():
    assert ev.evaluate(store_for(), CASES) == {"questions": 15, "hit@1": 6, "hit@3": 12, "leaks": 0}


def test_the_metric_catches_a_prefix_search_leak():
    store = store_for()
    buggy = lambda user, q: store.search(("memories",), query=q, limit=3)  # noqa: E731  the bug: no per-user namespace
    assert ev.evaluate(store, CASES, search=buggy)["leaks"] > 0


def test_cross_session_recall_through_the_graph_matches_the_retrieval_metric_and_never_crosses_users():
    store = ev.build_store([], FakeEmbeddings(256), 256)
    llm = ScriptedChatModel(responses=[lambda msgs: msgs[0].text], repeat_last=True)  # echoes the system prompt
    owner = {f["text"]: c["user"] for c in CASES for f in c["facts"]}
    hits = 0
    for case in CASES:
        facts = [mc.Fact(text=f["text"], key=f["key"], confidence=0.95) for f in case["facts"]]
        extractor = ScriptedChatModel(responses=[mc.Facts(facts=facts)]).with_structured_output(mc.Facts)
        graph = mg.build_graph(llm, extractor, store=store, checkpointer=InMemorySaver())
        mg.say(graph, case["user"], f"{case['user']}-1", "제 소개를 드립니다.")  # session 1 writes the memories
    for case in CASES:
        graph = mg.build_graph(llm, None, store=store, checkpointer=InMemorySaver())
        for n, item in enumerate(case["questions"]):
            system = mg.say(graph, case["user"], f"{case['user']}-new-{n}", item["q"])  # a brand-new thread each time
            texts = [t for t in owner if t in system]
            assert texts and all(owner[t] == case["user"] for t in texts)
            expected = next(f["text"] for f in case["facts"] if f["key"] == item["expect"])
            hits += expected in system
    assert hits == 12  # the same hit@3 the retrieval-only evaluation reports


def test_main_prints_the_offline_baseline_and_skips_the_real_run_without_a_key(capsys):
    ev.main()
    out = capsys.readouterr().out
    assert "'hit@1': 6" in out and "'hit@3': 12" in out and "'leaks': 0" in out and "건너뜁니다" in out
