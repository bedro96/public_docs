from __future__ import annotations

import asyncio
import threading

import httpx
import openai
import pytest
from langchain_core.messages import HumanMessage

from ch12_helpers import FlakyDashScope, break_stream, load, truncate_stream
from qwenlab.models import get_chat_model

retry = load("05_retry_backoff")
fb = load("06_breaker_fallback")
lim = load("07_rate_limiter")
stream = load("08_stream_recovery")
idem = load("08b_idempotency")

NO_JITTER = lambda: 0.0  # noqa: E731
FULL = lambda: 1.0  # noqa: E731


def llm_for(fake: FlakyDashScope, model: str | None = None):
    http, _ = fake.clients()
    return get_chat_model("chat", model=model, http_client=http, max_retries=0)  # SDK retries off: our layer owns the policy


def test_429_retry_after_is_honoured_as_a_floor():
    fake = FlakyDashScope([429, 429, None], retry_after="2")
    llm, sleeps = llm_for(fake), []
    msg = retry.call_with_retry(lambda: llm.invoke("hi"), sleep=sleeps.append, rng=NO_JITTER)
    assert msg.content == "OK" and fake.attempts == 3
    assert sleeps == [2.0, 2.0], "Retry-After wins over a tiny jittered delay"


def test_backoff_is_exponential_with_full_jitter_and_capped():
    policy = retry.RetryPolicy(max_attempts=6, base=0.5, cap=4.0, max_total_wait=100)
    assert [retry.backoff_delay(a, policy, None, FULL) for a in range(5)] == [0.5, 1.0, 2.0, 4.0, 4.0]
    assert retry.backoff_delay(3, policy, None, lambda: 0.25) == 1.0


@pytest.mark.parametrize("script,expected", [([500, None], 2), (["timeout", None], 2), ([503, 502, None], 3),
                                              ([(429, "Throttling.AllocationQuota"), None], 2), ([(429, "Throttling.BurstRate"), None], 2)])
def test_transient_failures_are_retried(script, expected):
    fake = FlakyDashScope(script)
    llm = llm_for(fake)
    assert retry.call_with_retry(lambda: llm.invoke("hi"), sleep=lambda s: None, rng=NO_JITTER).content == "OK"
    assert fake.attempts == expected


@pytest.mark.parametrize("script", [[401], [(403, "BudgetLimitExceeded")], [(403, "Arrearage")], [(400, "data_inspection_failed")], [(400, "context_length_exceeded")]])
def test_permanent_failures_are_not_retried(script):
    fake = FlakyDashScope(script)
    llm = llm_for(fake)
    with pytest.raises(openai.APIStatusError):
        retry.call_with_retry(lambda: llm.invoke("hi"), sleep=lambda s: pytest.fail("must not sleep"))
    assert fake.attempts == 1


def test_wrong_key_returns_401_and_is_fatal():
    fake = FlakyDashScope([], api_key="the-real-key")
    llm = llm_for(fake)
    with pytest.raises(openai.AuthenticationError) as err:
        retry.call_with_retry(lambda: llm.invoke("hi"), sleep=lambda s: None)
    assert retry.classify(err.value).action == "fatal" and fake.attempts == 1


def test_gives_up_after_max_attempts_and_when_the_wait_budget_is_spent():
    fake = FlakyDashScope([500] * 10)
    llm = llm_for(fake)
    with pytest.raises(openai.InternalServerError):
        retry.call_with_retry(lambda: llm.invoke("hi"), retry.RetryPolicy(max_attempts=3), sleep=lambda s: None, rng=FULL)
    assert fake.attempts == 3
    fake = FlakyDashScope([429] * 10, retry_after="30")
    llm = llm_for(fake)
    with pytest.raises(openai.RateLimitError):
        retry.call_with_retry(lambda: llm.invoke("hi"), retry.RetryPolicy(max_attempts=5, max_total_wait=45), sleep=lambda s: None)
    assert fake.attempts == 2, "second 30 s hint would exceed the 45 s budget, so stop and let the fallback act"


def test_async_retry_over_the_wire():
    fake = FlakyDashScope([429, None], retry_after="1")
    http, ahttp = fake.clients()
    llm = get_chat_model("chat", http_client=http, http_async_client=ahttp, max_retries=0)
    waits = []

    async def fake_sleep(s):
        waits.append(s)

    msg = asyncio.run(retry.acall_with_retry(lambda: llm.ainvoke("hi"), sleep=fake_sleep, rng=NO_JITTER))
    assert msg.content == "OK" and waits == [1.0]


def test_classify_without_a_response_object():
    assert retry.classify(openai.APITimeoutError(request=httpx.Request("POST", "https://x"))).action == "retry"
    assert retry.classify(ValueError("bug")).action == "fatal"
    assert retry.parse_retry_after({"retry-after-ms": "1500"}) == 1.5 and retry.parse_retry_after({"retry-after": "abc"}) is None


# ---- breaker + fallback
def test_circuit_breaker_state_machine():
    now = [0.0]
    cb = fb.CircuitBreaker(threshold=2, reset_after=30, clock=lambda: now[0])
    assert cb.state == "closed" and cb.allow()
    cb.failure(); cb.failure()  # noqa: E702
    assert cb.state == "open" and not cb.allow()
    now[0] = 31
    assert cb.state == "half_open" and cb.allow() and not cb.allow(), "only one probe"
    cb.failure()
    assert cb.state == "open", "a failed probe re-opens immediately"
    now[0] = 62
    assert cb.allow()
    cb.success()
    assert cb.state == "closed" and cb.failures == 0


def make_chain(fake: FlakyDashScope, **kw):
    http, _ = fake.clients()
    llms = {m: get_chat_model("chat", model=m, http_client=http, max_retries=0) for m in fb.CHAIN}
    return fb.FallbackChain(lambda m, msgs: llms[m].invoke(msgs), sleep=lambda s: None, rng=NO_JITTER, **kw)


def test_fallback_walks_the_chain_on_transient_errors():
    fake = FlakyDashScope([500, 500, None])
    res = make_chain(fake).invoke([HumanMessage("hi")])
    assert fake.models_seen == ["qwen4-max", "qwen4-max", "qwen3.7-plus"]
    assert (res.model, res.degraded, res.message.content) == ("qwen3.7-plus", True, "OK")
    assert res.trail == ["qwen4-max: 500 InternalError", "qwen3.7-plus: ok"]


def test_primary_success_is_not_degraded():
    fake = FlakyDashScope([])
    res = make_chain(fake).invoke([HumanMessage("hi")])
    assert res.model == "qwen4-max" and not res.degraded and fake.attempts == 1


def test_retired_model_404_falls_back_immediately_and_trips_the_breaker():
    fake = FlakyDashScope([(404, "model_not_found"), None, None])
    chain = make_chain(fake)
    assert chain.invoke([HumanMessage("hi")]).model == "qwen3.7-plus"
    assert fake.attempts == 2, "no retries for a missing model"
    assert chain.breakers["qwen4-max"].state == "open"
    chain.invoke([HumanMessage("again")])
    assert fake.models_seen[2] == "qwen3.7-plus", "the open breaker skips the dead model without spending a request"


def test_bad_key_does_not_fall_back():
    fake = FlakyDashScope([], api_key="other")
    with pytest.raises(openai.AuthenticationError):
        make_chain(fake).invoke([HumanMessage("hi")])
    assert fake.attempts == 1


def test_all_models_failing_raises_with_every_cause():
    fake = FlakyDashScope([500] * 20)
    with pytest.raises(fb.AllModelsFailed) as err:
        make_chain(fake).invoke([HumanMessage("hi")])
    assert set(err.value.causes) == set(fb.CHAIN) and fake.attempts == 6


# ---- limiter
def test_token_bucket_smooths_requests():
    now = [0.0]
    b = lim.TokenBucket(rpm=60, burst=2, clock=lambda: now[0])
    assert [b.reserve(), b.reserve(), b.reserve()] == [0.0, 0.0, 1.0]
    now[0] = 10
    assert b.reserve() == 0.0


def test_tpm_window_waits_for_old_events_to_age_out():
    now = [0.0]
    w = lim.SlidingWindow(1000, clock=lambda: now[0])
    assert w.reserve(600) == 0
    now[0] = 10
    assert w.reserve(600) == 50, "600+600 > 1000: wait until the first event leaves the 60 s window"
    now[0] = 70
    assert w.reserve(300) == 0


def test_limiter_caps_concurrency_and_uses_published_limits():
    assert lim.RateLimiter.for_model("qwen3.7-max").bucket.rate == pytest.approx(600 * 0.8 / 60)
    assert lim.RateLimiter.for_model("qwen3.8-flash").bucket.rate == pytest.approx(600 * 0.8 / 60), "unconfirmed RPM -> conservative default"

    async def run():
        limiter = lim.RateLimiter(rpm=60_000, tpm=10**9, max_concurrency=3)
        active = peak = 0

        async def job():
            nonlocal active, peak
            async with limiter.slot(10):
                active += 1
                peak = max(peak, active)
                await asyncio.sleep(0.005)
                active -= 1

        await asyncio.gather(*(job() for _ in range(12)))
        return peak

    assert asyncio.run(run()) == 3


# ---- streams + idempotency
def test_complete_stream_is_complete():
    fake = FlakyDashScope([], responder=lambda b: {"content": "하나 둘 셋 넷 다섯"})
    out = stream.collect_stream(llm_for(fake), [HumanMessage("x")])
    assert out.complete and out.text.strip() == "하나 둘 셋 넷 다섯" and fake.inner.chat_bodies()[0]["stream"] is True


def test_silently_truncated_stream_is_detected():
    fake = FlakyDashScope([truncate_stream(4)], responder=lambda b: {"content": "하나 둘 셋 넷 다섯 여섯"})
    out = stream.collect_stream(llm_for(fake), [HumanMessage("x")])
    assert not out.complete and "finish_reason=None" in out.reason and out.text.startswith("하나")


def test_connection_reset_mid_stream_returns_the_partial_text():
    fake = FlakyDashScope([break_stream(4)], responder=lambda b: {"content": "하나 둘 셋 넷 다섯 여섯"})
    out = stream.collect_stream(llm_for(fake), [HumanMessage("x")])
    assert not out.complete and out.reason.startswith("interrupted") and out.text.strip() != ""


def test_recovery_asks_the_model_to_continue_from_the_partial_answer():
    fake = FlakyDashScope([break_stream(4), None], responder=lambda b: {"content": "하나 둘 셋 넷 다섯 여섯"})
    out = stream.stream_with_recovery(llm_for(fake), [HumanMessage("x")])
    assert out.resumed and out.complete
    second = fake.inner.chat_bodies()[1]["messages"]
    assert second[-2]["role"] == "assistant" and "이어서" in second[-1]["content"]


def test_idempotency_key_is_stable_and_scoped_to_the_user():
    key = idem.request_key("u1", {"order": 7, "q": "환불"})
    assert key == idem.request_key("u1", {"q": "환불", "order": 7}) != idem.request_key("u2", {"order": 7, "q": "환불"})
