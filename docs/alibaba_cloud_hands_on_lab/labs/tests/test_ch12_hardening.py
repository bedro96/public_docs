"""Regression tests for the QA findings on chapter 12 (concurrency, idempotency, Retry-After, breaker probe, tiers, stream joins, eval gate, drain, tracing)."""
from __future__ import annotations

import asyncio
import random
import threading
import time
from email.utils import format_datetime
from datetime import datetime, timedelta, timezone

import openai
import pytest
from langchain_core.messages import HumanMessage

from ch12_helpers import FlakyDashScope, ai, load
from qwenlab.fakes import FakeDashScope, ScriptedChatModel
from qwenlab.models import get_chat_model

usage = load("01_usage_tracker")
report = load("02_cost_report")
retry = load("05_retry_backoff")
fb = load("06_breaker_fallback")
lim = load("07_rate_limiter")


# ---------------------------------------------------------------- P0-4 budget: reserve, then reconcile
def test_concurrent_calls_cannot_spend_past_the_budget():
    """Ten simultaneous calls used to pass the 'spent < budget' check together and spend 38x the budget."""
    fake = FakeDashScope(responder=lambda body: (time.sleep(0.1), {"content": "OK"})[1])
    http, _ = fake.clients()
    llm = get_chat_model("chat", http_client=http, max_retries=0, max_tokens=200)
    worst = usage.usd("qwen3.7-plus", usage.estimate_input_tokens([[HumanMessage("안녕")]]), 200)
    budget = worst * 3.5  # three reservations fit, the fourth does not
    tracker, gate, outcomes = usage.UsageTracker(budget_usd=budget), threading.Barrier(10), []

    def call():
        gate.wait()
        try:
            llm.invoke("안녕", config={"callbacks": [tracker]})
            outcomes.append("ok")
        except usage.BudgetExceeded:
            outcomes.append("refused")

    threads = [threading.Thread(target=call) for _ in range(10)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert outcomes.count("ok") == 3 and outcomes.count("refused") == 7
    assert tracker.spent <= budget and tracker.reserved == 0, "every hold is turned into a real record"


def test_reservation_is_released_when_the_call_fails():
    fake = FlakyDashScope([500])
    http, _ = fake.clients()
    llm = get_chat_model("chat", http_client=http, max_retries=0, max_tokens=100)
    tracker = usage.UsageTracker(budget_usd=0.001)
    with pytest.raises(openai.InternalServerError):
        llm.invoke("안녕", config={"callbacks": [tracker]})
    assert tracker.reserved == 0 and tracker.spent == 0
    assert llm.invoke("안녕", config={"callbacks": [tracker]}).content == "OK", "the failed attempt did not eat the budget"


def test_unset_max_tokens_reserves_the_declared_default_not_zero():
    tracker = usage.UsageTracker(budget_usd=0.0001, default_max_tokens=5000)
    with pytest.raises(usage.BudgetExceeded) as err:
        ScriptedChatModel(responses=[ai("x", 1, 1)]).invoke("hi", config={"callbacks": [tracker]})
    assert err.value.requested > 0.0001 and tracker.reserved == 0 and tracker.records == []


# ---------------------------------------------------------------- P1-11 tiered input price
@pytest.mark.parametrize("input_tokens,expected_in", [(1, 0.4), (256_000, 0.4), (256_001, 1.2), (300_000, 1.2), (1_000_000, 1.2)])
def test_plan_costs_uses_the_tier_of_one_request(input_tokens, expected_in):
    plan = report.plan_costs("qwen3.7-plus", prefix=0, variable=input_tokens, output=100, calls=1)
    out_price = 1.6 if expected_in == 0.4 else 4.8
    assert plan["plain"] == pytest.approx((input_tokens * expected_in + 100 * out_price) / 1e6)


def test_300k_input_is_priced_in_the_dearer_tier_and_beyond_the_last_tier_is_an_error():
    assert report.plan_costs("qwen3.7-plus", 100_000, 200_000, 100, 1)["plain"] == pytest.approx(0.36048)
    with pytest.raises(ValueError, match="구간"):
        report.plan_costs("qwen3.7-plus", 0, 1_000_001, 100, 1)


# ---------------------------------------------------------------- P1-5 Retry-After
NOW = datetime(2026, 12, 19, 12, 0, 0, tzinfo=timezone.utc)


def http_date(seconds_ahead: float) -> str:
    return format_datetime(NOW + timedelta(seconds=seconds_ahead), usegmt=True)


@pytest.mark.parametrize("headers,expected", [
    ({"retry-after": "30"}, 30), ({"retry-after": " 7 "}, 7), ({"retry-after": "1.5"}, 1.5), ({"retry-after-ms": "2500"}, 2.5),
    ({"retry-after": http_date(45)}, 45), ({"retry-after": http_date(-30)}, 0), ({"retry-after": "Wed, 21 Oct 2037 07:28:00 GMT"}, 3600.0),
    ({"retry-after": "99999999"}, 3600.0), ({"retry-after": "abc"}, None), ({"retry-after": "nan"}, None), ({"retry-after": "inf"}, None), ({}, None),
    ({"retry-after": "9" * 310}, 3600.0), ({"retry-after-ms": "9" * 400}, 3600.0), ({"retry-after": "9" * 5000}, 3600.0),  # float() overflows to inf: still a long wait
    ({"retry-after": "1e400"}, None), ({"retry-after": "-5"}, None), ({"retry-after-ms": "-5"}, None), ({"retry-after": ""}, None),
    ({"retry-after-ms": "abc", "retry-after": "7"}, 7), ({"retry-after-ms": "inf", "retry-after": "7"}, 7),  # an unreadable header does not hide a readable one
])
def test_parse_retry_after(headers, expected):
    assert retry.parse_retry_after(headers, now=NOW.timestamp) == expected


def status_error(status: int, headers: dict):
    import httpx
    request = httpx.Request("POST", "https://example.test/v1/chat/completions")
    cls = {429: openai.RateLimitError, 503: openai.InternalServerError}[status]
    return cls("x", response=httpx.Response(status, headers=headers, request=request), body=None)


@pytest.mark.parametrize("status", [429, 503])
def test_retry_after_hint_applies_to_429_and_503(status):
    verdict = retry.classify(status_error(status, {"retry-after": "12"}))
    assert verdict.action == "retry" and verdict.retry_after == 12


@pytest.mark.parametrize("header", ["9" * 310, "99999999999", "abc", "nan", "", "1e400", "-5", "Not, a date"])
def test_a_429_with_a_hint_never_retries_at_once(header):
    """A 310-digit Retry-After used to parse to None, so the retry ran with the jittered delay (about 0 s). Now: a huge value gives up, garbage waits."""
    sleeps, calls = [], []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise status_error(429, {"retry-after": header})
        return "ok"

    verdict = retry.classify(status_error(429, {"retry-after": header}))
    assert verdict.retry_after is not None and verdict.retry_after >= retry.UNREADABLE_HINT_WAIT
    if verdict.retry_after > retry.RetryPolicy().max_total_wait:
        with pytest.raises(openai.RateLimitError):
            retry.call_with_retry(flaky, sleep=sleeps.append, rng=lambda: 0.0)
        assert sleeps == [], "gave up so the fallback chain can act; did not sleep for an hour and did not retry at once"
    else:
        assert retry.call_with_retry(flaky, sleep=sleeps.append, rng=lambda: 0.0) == "ok"
        assert sleeps == [retry.UNREADABLE_HINT_WAIT]


def test_a_response_without_any_retry_after_header_keeps_the_plain_jittered_backoff():
    assert retry.classify(status_error(503, {})).retry_after is None


def test_async_retry_applies_the_same_default_wait():
    sleeps, calls = [], []

    async def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise status_error(503, {"retry-after": "9" * 310 + "x"})
        return "ok"

    async def fake_sleep(seconds):
        sleeps.append(seconds)

    assert asyncio.run(retry.acall_with_retry(flaky, sleep=fake_sleep, rng=lambda: 0.0)) == "ok"
    assert sleeps == [retry.UNREADABLE_HINT_WAIT]


def test_http_date_retry_after_is_waited_out_and_a_hint_beyond_the_budget_gives_up():
    sleeps, calls = [], []

    def flaky():
        calls.append(1)
        if len(calls) == 1:
            raise status_error(503, {"retry-after": "20"})
        return "ok"

    assert retry.call_with_retry(flaky, retry.RetryPolicy(), sleep=sleeps.append, rng=lambda: 0.0) == "ok"
    assert sleeps and sleeps[0] >= 20, "waited at least what the server asked for"
    with pytest.raises(openai.InternalServerError):
        retry.call_with_retry(lambda: (_ for _ in ()).throw(status_error(503, {"retry-after": "3000"})), retry.RetryPolicy(max_total_wait=30), sleep=sleeps.append)


# ---------------------------------------------------------------- P1-6 half-open probe
def tripped_breaker():
    now = [0.0]
    cb = fb.CircuitBreaker(threshold=1, reset_after=30, clock=lambda: now[0])
    cb.failure()
    now[0] = 31
    return cb


def test_a_fatal_probe_releases_the_half_open_slot():
    cb = tripped_breaker()
    chain = fb.FallbackChain(lambda m, msgs: (_ for _ in ()).throw(status_error_auth()), chain=["m1"], sleep=lambda s: None)
    chain.breakers["m1"] = cb
    with pytest.raises(openai.AuthenticationError):
        chain.invoke([HumanMessage("x")])
    assert cb.probing is False and cb.state == "half_open" and cb.allow(), "the next request may probe; before the fix the model was dead forever"


def test_a_cancelled_probe_releases_the_half_open_slot_too():
    cb = tripped_breaker()

    def cancelled(model, msgs):
        raise asyncio.CancelledError

    chain = fb.FallbackChain(cancelled, chain=["m1"], sleep=lambda s: None)
    chain.breakers["m1"] = cb
    with pytest.raises(asyncio.CancelledError):
        chain.invoke([HumanMessage("x")])
    assert cb.probing is False


def status_error_auth():
    import httpx
    request = httpx.Request("POST", "https://example.test/v1/chat/completions")
    return openai.AuthenticationError("bad key", response=httpx.Response(401, request=request), body=None)


@pytest.mark.parametrize("ending,state", [("success", "closed"), ("failure", "open"), ("trip", "open"), ("release", "half_open")])
def test_every_probe_outcome_clears_the_probing_flag(ending, state):
    cb = tripped_breaker()
    assert cb.allow() and cb.probing and not cb.allow()
    getattr(cb, ending)()
    assert cb.probing is False and cb.state == state


# ---------------------------------------------------------------- P0-3 limiter
def test_four_simultaneous_reservations_respect_a_two_token_window():
    """RPM spacing (1 s) and a 2-token window together: the window must be charged at the time each request is really sent."""
    limiter, delays, gate = lim.RateLimiter(rpm=60, tpm=2, headroom=1.0, clock=lambda: 0.0), [], threading.Barrier(4)

    def go():
        gate.wait()
        delays.append(limiter.reserve(1))

    threads = [threading.Thread(target=go) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(delays) == [0, 1, 60, 61], "was [0, 1, 60, 60]: the fourth request was sent inside the window of the third"


def test_oversized_reservations_are_rejected_instead_of_waiting_zero():
    with pytest.raises(lim.ReservationImpossible, match="never be admitted"):
        lim.SlidingWindow(1000, clock=lambda: 0.0).reserve(1001)
    with pytest.raises(lim.ReservationImpossible):
        lim.TokenBucket(rpm=60, burst=2, clock=lambda: 0.0).reserve(3)
    limiter = lim.RateLimiter(rpm=600, tpm=1000, headroom=1.0, clock=lambda: 0.0)
    with pytest.raises(lim.ReservationImpossible):
        limiter.reserve(1001)
    assert len(limiter.window.events) == 0 and limiter.reserve(1000) == 0, "a rejected request books nothing"


def test_scheduled_send_times_never_exceed_the_limit_in_any_window():
    rng, now, tpm = random.Random(7), [0.0], 1000
    limiter, sent = lim.RateLimiter(rpm=120, tpm=tpm, headroom=1.0, clock=lambda: now[0]), []
    for _ in range(200):
        now[0] += rng.uniform(0, 8)
        tokens = rng.randint(1, 600)
        sent.append((now[0] + limiter.reserve(tokens), tokens))
    for at, _ in sent:
        assert sum(n for t, n in sent if t + 60 > at >= t) <= tpm


def test_window_search_terminates_with_float_timestamps():
    """`ts > t - 60` rounds wrongly for monotonic-clock floats and the search never ended; 200 reservations must finish at once."""
    rng, now = random.Random(1), [123456.789]
    window = lim.SlidingWindow(1000, clock=lambda: now[0])
    for _ in range(200):
        now[0] += rng.uniform(0, 3)
        window.reserve(rng.randint(1, 900))


def test_asyncio_slots_are_scheduled_by_send_time():
    async def run():
        sends, clock = [], lambda: 0.0

        async def fake_sleep(seconds):
            sends.append(seconds)

        limiter = lim.RateLimiter(rpm=6000, tpm=2, max_concurrency=10, clock=clock, sleep=fake_sleep, headroom=1.0)

        async def job():
            async with limiter.slot(1):
                pass

        await asyncio.gather(*(job() for _ in range(5)))
        with pytest.raises(lim.ReservationImpossible):
            async with limiter.slot(3):
                pass
        async with limiter.slot(1):  # the failed slot gave its concurrency permit back
            pass
        return sorted(sends)

    assert asyncio.run(run())[:3] == [60, 60, 120]


# ---------------------------------------------------------------- limiter: one send time for ALL limits
def assert_both_windows_hold(sends, rpm, tpm):
    """sends: [(send_time, tokens)]; no 60 s window starting at any send may hold more than rpm requests or tpm tokens."""
    eps = 1e-6  # `now + delay` rebuilds the send time with a rounding error of an ulp
    for at, _ in sends:
        window = [n for t, n in sends if at - eps <= t < at + 60 - eps]
        assert len(window) <= rpm and sum(window) <= tpm, f"window at {at}: {len(window)} requests / {sum(window)} tokens"


def test_a_big_reservation_then_fifty_small_ones_are_spread_not_stacked():
    """RPM 60, TPM 100: the 50 one-token requests wait for the 100-token one to leave the window, but must not all be sent at that same instant."""
    limiter = lim.RateLimiter(rpm=60, tpm=100, headroom=1.0, clock=lambda: 0.0)
    sends = [(limiter.reserve(100), 100)] + [(limiter.reserve(1), 1) for _ in range(50)]
    assert sends[0][0] == 0 and [at for at, _ in sends[1:]] == [60 + i for i in range(50)], "was [60] * 50: the bucket was charged at t=0, the window at t=60"
    assert_both_windows_hold(sends, rpm=60, tpm=100)


def test_the_same_spread_holds_under_threads():
    limiter, delays, gate = lim.RateLimiter(rpm=60, tpm=100, headroom=1.0, clock=lambda: 0.0), [], threading.Barrier(51)
    delays.append(limiter.reserve(100))

    def go():
        gate.wait()
        delays.append(limiter.reserve(1))

    threads = [threading.Thread(target=go) for _ in range(50)]
    [t.start() for t in threads]
    gate.wait()
    [t.join() for t in threads]
    assert sorted(delays) == [0] + [60 + i for i in range(50)]


def test_the_same_spread_holds_under_asyncio():
    async def run():
        sleeps = []

        async def fake_sleep(seconds):
            sleeps.append(seconds)

        limiter = lim.RateLimiter(rpm=60, tpm=100, max_concurrency=100, clock=lambda: 0.0, sleep=fake_sleep, headroom=1.0)

        async def job(tokens):
            async with limiter.slot(tokens):
                pass

        await job(100)
        await asyncio.gather(*(job(1) for _ in range(50)))
        return sorted(sleeps)

    assert asyncio.run(run()) == [60 + i for i in range(50)]


def test_random_reservations_satisfy_both_the_request_and_the_token_window():
    rng, now, rpm, tpm = random.Random(11), [0.0], 120, 1000
    limiter, sends = lim.RateLimiter(rpm=rpm, tpm=tpm, headroom=1.0, clock=lambda: now[0]), []
    for _ in range(300):
        now[0] += rng.uniform(0, 1)
        tokens = rng.choice([1, 1, 5, 40, 300, 900])
        sends.append((now[0] + limiter.reserve(tokens), tokens))
    assert_both_windows_hold(sends, rpm, tpm)
    assert all(b[0] >= a[0] - 1e-6 for a, b in zip(sends, sends[1:])), "FIFO: nobody overtakes an earlier reservation"


@pytest.mark.parametrize("bad", [-1, -0.5, float("nan"), float("inf"), None, "5"])
def test_negative_nan_and_non_numeric_token_counts_are_rejected_and_book_nothing(bad):
    limiter = lim.RateLimiter(rpm=60, tpm=100, headroom=1.0, clock=lambda: 0.0)
    with pytest.raises(ValueError, match="finite number"):
        limiter.reserve(bad)
    assert not limiter.window.events and not limiter.rpm_window.events and limiter.bucket.tokens == limiter.bucket.capacity
    assert limiter.reserve(100) == 0, "the rejected call did not shrink the window (a negative amount would have refunded it)"
