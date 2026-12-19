"""P0-2 / P1-7: a retry must not repeat a side effect that already happened; a continuation must not be reported complete when it is a guess."""
from __future__ import annotations

import sqlite3
import threading
import time

import httpx
import pytest
from langchain_core.messages import AIMessageChunk, HumanMessage

from ch12_helpers import FlakyDashScope, break_stream, load
from qwenlab.models import get_chat_model

stream = load("08_stream_recovery")
idem = load("08b_idempotency")


def charging_effect(provider, payload, crash_once=None):
    def effect(key):
        charge = provider.charge(key, payload["amount"])
        if crash_once and crash_once.pop():
            raise TimeoutError("died after the provider charged")
        return charge
    return effect


def test_crash_after_the_charge_does_not_charge_twice_on_retry():
    provider, payload = idem.FakePaymentProvider(), {"order": 7, "amount": 12000}
    store, key = idem.IdempotencyStore(), idem.request_key("u1", payload)
    effect = charging_effect(provider, payload, crash_once=[True])
    with pytest.raises(TimeoutError):
        store.run_once(key, payload, effect)
    first = store.run_once(key, payload, effect)
    assert len(provider.charges) == 1 and first == {"id": "ch_1", "amount": 12000}
    assert store.run_once(key, payload, lambda k: pytest.fail("a stored result is replayed, not recomputed")) == first


def test_a_dead_process_blocks_duplicates_only_until_its_lease_expires():
    now = [0.0]
    store, payload = idem.IdempotencyStore(lease=30, clock=lambda: now[0]), {"a": 1}
    assert store._claim("k", idem.fingerprint(payload))[0] == "run"  # claimed, then the process was killed: nothing else ever happens
    with pytest.raises(idem.InFlight):
        store.run_once("k", payload, lambda key: "x")
    now[0] = 31
    provider = idem.FakePaymentProvider()
    assert store.run_once("k", payload, lambda key: provider.charge(key, 1))["id"] == "ch_1"


def test_an_in_flight_duplicate_gets_409_semantics_and_the_effect_runs_once():
    store, payload, started, release, calls = idem.IdempotencyStore(), {"a": 1}, threading.Event(), threading.Event(), []

    def slow(key):
        calls.append(key)
        started.set()
        release.wait(5)
        return "done"

    results = []
    worker = threading.Thread(target=lambda: results.append(store.run_once("k", payload, slow)))
    worker.start()
    assert started.wait(5)
    with pytest.raises(idem.InFlight):
        store.run_once("k", payload, slow)
    release.set()
    worker.join()
    assert results == ["done"] and calls == ["k"] and store.run_once("k", payload, slow) == "done"


def test_same_key_with_a_different_payload_is_rejected():
    store = idem.IdempotencyStore()
    store.run_once("k", {"amount": 1}, lambda key: "a")
    with pytest.raises(idem.KeyReused):
        store.run_once("k", {"amount": 2}, lambda key: "b")


def test_a_definite_failure_releases_the_claim_so_the_retry_runs():
    store, payload = idem.IdempotencyStore(), {"a": 1}

    def refused(key):
        raise idem.DefiniteFailure("connection refused before sending")

    with pytest.raises(idem.DefiniteFailure):
        store.run_once("k", payload, refused)
    assert store.run_once("k", payload, lambda key: "ok") == "ok"


def test_atomic_effect_and_result_commit_together_or_not_at_all():
    store, payload = idem.IdempotencyStore(), {"order": 7}
    store.db.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY, note TEXT)")
    crash = [True]

    def effect(conn: sqlite3.Connection):
        conn.execute("INSERT INTO orders (note) VALUES ('paid')")
        if crash and crash.pop():
            raise RuntimeError("crash after the write, before the commit")
        return {"rows": conn.execute("SELECT count(*) FROM orders").fetchone()[0]}

    with pytest.raises(RuntimeError):
        store.run_atomic("k", payload, effect)
    assert store.db.execute("SELECT count(*) FROM orders").fetchone()[0] == 0, "rolled back with the claim: nothing half done"
    assert store.run_atomic("k", payload, effect) == {"rows": 1}
    assert store.run_atomic("k", payload, effect) == {"rows": 1} and store.db.execute("SELECT count(*) FROM orders").fetchone()[0] == 1


def test_concurrent_duplicates_run_the_effect_once():
    store, payload, calls, results = idem.IdempotencyStore(), {"a": 1}, [], []

    def effect(key):
        calls.append(key)
        time.sleep(0.05)
        return "paid"

    def go():
        try:
            results.append(store.run_once("k", payload, effect))
        except idem.InFlight:
            results.append("in-flight")

    threads = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(calls) == 1 and results.count("paid") >= 1 and set(results) <= {"paid", "in-flight"}


@pytest.mark.parametrize("a_exit", ["definite", "unknown", "success"])
def test_a_stale_owner_cannot_settle_over_a_newer_claim(a_exit):
    """A stalls past its lease, B re-claims the key, then A settles late: A must not delete / expire / overwrite B's claim, or C would run beside B."""
    now, payload, calls, out = [0.0], {"a": 1}, [], {}
    store = idem.IdempotencyStore(lease=30, clock=lambda: now[0])
    a_in, a_go, b_in, b_go = (threading.Event() for _ in range(4))

    def effect_a(key):
        calls.append("A")
        a_in.set()
        a_go.wait(5)
        if a_exit == "success":
            return "a"
        raise idem.DefiniteFailure("late") if a_exit == "definite" else TimeoutError("late")

    def effect_b(key):
        calls.append("B")
        b_in.set()
        b_go.wait(5)
        return "b"

    def run(name, effect):
        try:
            out[name] = store.run_once("k", payload, effect)
        except BaseException as exc:
            out[name] = type(exc)

    ta = threading.Thread(target=run, args=("A", effect_a))
    ta.start()
    assert a_in.wait(5)
    now[0] = 31  # A's lease is over
    tb = threading.Thread(target=run, args=("B", effect_b))
    tb.start()
    assert b_in.wait(5)
    a_go.set()  # A settles now, while B holds the key
    ta.join()
    assert out["A"] == {"success": "a", "definite": idem.DefiniteFailure, "unknown": TimeoutError}[a_exit]
    with pytest.raises(idem.InFlight):
        store.run_once("k", payload, lambda key: calls.append("C"))
    b_go.set()
    tb.join()
    assert out["B"] == "b"
    assert store.run_once("k", payload, lambda key: pytest.fail("replayed, not recomputed")) == "b"
    assert calls == ["A", "B"], "C never ran the effect beside B"


# ---- continuations
@pytest.mark.parametrize("first,second,text,trusted", [
    ("하나 둘 셋 넷", "다섯 여섯", "하나 둘 셋 넷다섯 여섯", True),
    ("하나 둘 셋 넷", "하나 둘 셋 넷 다섯 여섯", "하나 둘 셋 넷 다섯 여섯", True),  # restarted from the top
    ("가나다라마바사 아자차카타파", "아자차카타파하하", "가나다라마바사 아자차카타파하하", True),  # repeated the tail: trimmed
    ("ABC", "ABCDEF", "ABCABCDEF", False),  # too short to tell a restart from a coincidence
    ("prefixABCDEF", "ABCDEFtail", "prefixABCDEFtail", True),  # exactly min_overlap characters repeated
    ("prefixABC", "ABCtail", "prefixABCABCtail", False),  # 3 repeated characters: a duplicate or a coincidence, so not trusted
    ("prefixAB", "ABtail", "prefixABABtail", False),
    ("prefixA", "Atail", "prefixAAtail", True),  # one character is too common (Korean endings!) to distrust every join
    ("단락 끝.\n\n", "\n\n다음 단락", "단락 끝.\n\n\n\n다음 단락", True),  # a shared blank line is not evidence of a repeat
    ("첫째 문장입니다. 둘째 문장입니다. 셋째 문장", "둘째 문장입니다. 셋째 문장 끝", "첫째 문장입니다. 둘째 문장입니다. 셋째 문장 끝", True),
    ("첫째 문장입니다. 둘째 문장입니다. 셋째", "첫째 문장입니다. 다시 처음부터 말하면", "첫째 문장입니다. 둘째 문장입니다. 셋째첫째 문장입니다. 다시 처음부터 말하면", False),
])
def test_join_continuation(first, second, text, trusted):
    assert stream.join_continuation(first, second) == (text, trusted)


class Streams:
    """An llm whose stream() plays one script per call: ("chunks...", ends) with ends = "stop" (finish_reason=stop) or "cut" (connection reset)."""

    def __init__(self, *scripts):
        self.scripts, self.calls = list(scripts), 0

    def stream(self, messages):
        chunks, ends = self.scripts[self.calls]
        self.calls += 1
        for c in chunks:
            yield AIMessageChunk(content=c, response_metadata={})
        if ends == "cut":
            raise httpx.ReadError("connection reset by peer")
        yield AIMessageChunk(content="", response_metadata={"finish_reason": "stop"})


@pytest.mark.parametrize("partial,continuation,final,complete", [
    (["prefix", "ABC", "DEF"], ["ABC", "DEF", "tail"], "prefixABCDEFtail", True),  # was emitted as prefixABCDEFABCDEFtail
    (["하나 둘 ", "셋 넷"], ["하나 둘 ", "셋 넷 다섯 ", "여섯"], "하나 둘 셋 넷 다섯 여섯", True),  # restart: only the new part is shown
    (["prefix", "ABC"], ["ABC", "tail"], "prefixABCABCtail", False),  # ambiguous overlap: shown as it is, flagged
    (["하나 둘 셋 넷"], ["다섯 ", "여섯"], "하나 둘 셋 넷다섯 여섯", True),
])
def test_what_the_reader_is_shown_equals_the_returned_text(partial, continuation, final, complete):
    llm, shown = Streams((partial, "cut"), (continuation, "stop")), []
    out = stream.stream_with_recovery(llm, [HumanMessage("x")], on_text=shown.append)
    assert out.text == final and "".join(shown) == final, f"shown {''.join(shown)!r}"
    assert out.resumed and out.complete is complete and (complete or "not trusted" in out.reason)
    assert shown[: len(partial)] == partial, "the first part still streams live, chunk by chunk"


def test_a_continuation_that_is_cut_again_is_shown_and_reported_incomplete():
    shown = []
    out = stream.stream_with_recovery(Streams((["prefixABCDEF"], "cut"), (["ABCDEFta"], "cut")), [HumanMessage("x")], on_text=shown.append)
    assert out.text == "prefixABCDEFta" and "".join(shown) == out.text and not out.complete and out.reason.startswith("interrupted")


def test_a_repeated_continuation_is_not_reported_complete():
    fake = FlakyDashScope([break_stream(4), None], responder=lambda b: {"content": "A B C"} if len(fake.inner.chat_bodies()) < 2 else {"content": "A B C D E F"})
    out = stream.stream_with_recovery(get_chat_model("chat", http_client=fake.clients()[0], max_retries=0), [HumanMessage("x")])
    assert out.resumed and not out.complete and "not trusted" in out.reason
