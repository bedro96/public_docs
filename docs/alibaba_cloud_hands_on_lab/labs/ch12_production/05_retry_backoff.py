"""Chapter 12 · 05 — retry with exponential backoff + full jitter, honouring Retry-After, and only for errors that can recover."""
from __future__ import annotations

import asyncio
import random
import re
import time
from dataclasses import dataclass
from datetime import timezone
from email.utils import parsedate_to_datetime
from typing import Awaitable, Callable, Literal, TypeVar

import openai

T = TypeVar("T")
Action = Literal["retry", "fallback", "fatal"]
# 403 BudgetLimitExceeded / Arrearage / FreeTierOnly and 400 data_inspection_failed look "temporary" but only a human or a code change fixes them.
FALLBACK_CODES = ("Model.AccessDenied",)


@dataclass(frozen=True)
class Verdict:
    action: Action
    reason: str
    retry_after: float | None = None


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 4
    base: float = 0.5
    cap: float = 20.0
    max_total_wait: float = 45.0  # give up (and let the fallback chain act) instead of sleeping for minutes


UNREADABLE_HINT_WAIT = 5.0  # a 429/503 whose Retry-After exists but cannot be read still means "slow down": wait this long, never retry at once
NUMBER = re.compile(r"(?=.*[0-9])[0-9]*\.?[0-9]*")  # ASCII digits with an optional fraction: no signs, exponents, inf or nan


def _seconds(name: str, raw: str, now: Callable[[], float]) -> float | None:
    """Unclamped seconds from one header value; None if unreadable; inf if it is a number too big for a float."""
    if NUMBER.fullmatch(raw):
        return float(raw) / (1000 if name == "retry-after-ms" else 1)  # float("9" * 310) is inf: an overflow is a long wait, not garbage
    if name == "retry-after-ms":
        return None
    try:
        when = parsedate_to_datetime(raw)
        return (when if when.tzinfo else when.replace(tzinfo=timezone.utc)).timestamp() - now()
    except (ValueError, TypeError, OverflowError):
        return None


def parse_retry_after(headers, now: Callable[[], float] = time.time, ceiling: float = 3600.0) -> float | None:
    """Seconds to wait from `retry-after-ms`, or `retry-after` as delta-seconds ("30") or HTTP-date ("Wed, 21 Oct 2026 07:28:00 GMT").
    Anything bigger than `ceiling` (including a number that overflows a float) is clamped to it, so an absurd header becomes "wait the maximum",
    never "no hint"; a date in the past -> 0. An absent or unreadable header -> None (classify turns an unreadable one into UNREADABLE_HINT_WAIT).
    A value longer than the remaining wait budget makes call_with_retry give up instead of sleeping."""
    for name in ("retry-after-ms", "retry-after"):
        raw = headers.get(name)
        if raw is not None and (seconds := _seconds(name, raw.strip(), now)) is not None:
            return min(max(0.0, seconds), ceiling)
    return None


def server_hint(headers) -> float | None:
    hint = parse_retry_after(headers)
    present = headers.get("retry-after-ms") is not None or headers.get("retry-after") is not None
    return UNREADABLE_HINT_WAIT if hint is None and present else hint


def classify(exc: BaseException) -> Verdict:
    if isinstance(exc, openai.APITimeoutError | openai.APIConnectionError):  # httpx transport errors; anything else (a bug, a policy block) is not retried
        return Verdict("retry", "timeout/connection")
    status = getattr(exc, "status_code", None)
    code = str(getattr(exc, "code", "") or "")
    if status in (429, 503):  # 429: RPM, TPM (AllocationQuota), burst, overload and concurrency all clear with time; 503: the server's own hint
        hint = server_hint(exc.response.headers) if getattr(exc, "response", None) is not None else None
        return Verdict("retry", f"{status} {code}", hint)
    if status in (408, 409) or (status is not None and status >= 500):
        return Verdict("retry", f"{status} {code}")
    if status == 404 or (status == 403 and code.startswith(FALLBACK_CODES)):
        return Verdict("fallback", f"{status} {code} (model missing or retired)")
    return Verdict("fatal", f"{status} {code}" if status else type(exc).__name__)


def backoff_delay(attempt: int, policy: RetryPolicy, retry_after: float | None, rng: Callable[[], float]) -> float:
    """Full jitter: uniform(0, min(cap, base*2^attempt)). A server hint is a floor, never ignored."""
    jittered = rng() * min(policy.cap, policy.base * 2**attempt)
    return max(jittered, retry_after or 0.0)


def call_with_retry(fn: Callable[[], T], policy: RetryPolicy = RetryPolicy(), *, sleep: Callable[[float], None] = time.sleep,
                    rng: Callable[[], float] = random.random, on_retry: Callable[[int, float, Verdict], None] | None = None) -> T:
    waited = 0.0
    for attempt in range(policy.max_attempts):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            verdict = classify(exc)
            if verdict.action != "retry" or attempt == policy.max_attempts - 1:
                raise
            delay = backoff_delay(attempt, policy, verdict.retry_after, rng)
            if waited + delay > policy.max_total_wait:
                raise
            if on_retry:
                on_retry(attempt + 1, delay, verdict)
            sleep(delay)
            waited += delay
    raise AssertionError("unreachable")


async def acall_with_retry(fn: Callable[[], Awaitable[T]], policy: RetryPolicy = RetryPolicy(), *,
                           sleep: Callable[[float], Awaitable[None]] = asyncio.sleep, rng: Callable[[], float] = random.random) -> T:
    waited = 0.0
    for attempt in range(policy.max_attempts):
        try:
            return await fn()
        except Exception as exc:  # noqa: BLE001
            verdict = classify(exc)
            delay = backoff_delay(attempt, policy, verdict.retry_after, rng)
            if verdict.action != "retry" or attempt == policy.max_attempts - 1 or waited + delay > policy.max_total_wait:
                raise
            await sleep(delay)
            waited += delay
    raise AssertionError("unreachable")


def main() -> None:
    from qwenlab.config import MissingApiKeyError
    from qwenlab.models import get_chat_model

    try:
        llm = get_chat_model("cheap", max_retries=0)  # the SDK's own retries are off: this layer owns the policy
    except MissingApiKeyError as exc:
        print(exc)
        return
    msg = call_with_retry(lambda: llm.invoke("한 문장으로 인사해 주세요."),
                          on_retry=lambda n, d, v: print(f"재시도 {n}: {v.reason}, {d:.2f}s 대기"))
    print(msg.content)


if __name__ == "__main__":
    main()
