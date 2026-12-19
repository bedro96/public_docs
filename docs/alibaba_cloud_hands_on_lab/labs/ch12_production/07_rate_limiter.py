"""Chapter 12 · 07 — client-side limiter: RPM token bucket + RPM / TPM sliding windows + concurrency semaphore."""
from __future__ import annotations

import asyncio
import json
import math
import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Callable

LIMITS = json.loads((Path(__file__).resolve().parents[1] / "data/ch12/prices.json").read_text("utf-8"))["rate_limits"]


class ReservationImpossible(ValueError):
    """The request is larger than the whole bucket / window, so waiting can never make it fit."""

    def __init__(self, cost: int, capacity: float, what: str):
        super().__init__(f"{what}: a single request costs {cost} but the limit is {capacity:g}; it can never be admitted (split it or lower max_tokens)")
        self.cost, self.capacity = cost, capacity


def checked(amount: float, what: str) -> float:
    """A negative amount would refund the window and NaN would make every comparison False (= admitted at once): refuse both."""
    if not isinstance(amount, (int, float)) or not math.isfinite(amount) or amount < 0:
        raise ValueError(f"{what} must be a finite number >= 0, got {amount!r}")
    return amount


class TokenBucket:
    """Smooths RPM into RPS = rpm/60 with a small burst, because the service can also enforce per-second bursts.
    Take times must not go backwards (reservations are FIFO), so `stamp` may lie in the future: the time of the last scheduled send."""

    def __init__(self, rpm: int, burst: int | None = None, clock: Callable[[], float] = time.monotonic):
        self.rate, self.capacity, self.clock = rpm / 60.0, float(burst or max(1, rpm // 60)), clock
        self.tokens, self.stamp = self.capacity, clock()
        self._lock = threading.Lock()

    def _level(self, at: float) -> float:
        return min(self.capacity, self.tokens + (at - self.stamp) * self.rate)

    def wait_for(self, n: float, now: float) -> float:
        """Seconds from `now` until the bucket can pay for n tokens, behind everything already scheduled."""
        if checked(n, "tokens") > self.capacity:
            raise ReservationImpossible(n, self.capacity, "token bucket")
        at = max(now, self.stamp)
        level = self._level(at)
        return at - now + (0.0 if level >= n else (n - level) / self.rate)

    def take(self, n: float, at: float) -> None:
        """Pay for n tokens at the scheduled send time `at`."""
        self.tokens, self.stamp = self._level(at) - n, at

    def reserve(self, n: float = 1) -> float:
        """Take n tokens and return how long the caller must wait before using them (0 if available now)."""
        with self._lock:
            now = self.clock()
            wait = self.wait_for(n, now)
            self.take(n, now + wait)
            return wait


class SlidingWindow:
    """An amount (tokens, or 1 per request) spent in any 60 s window. A reservation is scheduled at its real send time, behind every earlier
    reservation (FIFO), so the sum of the amounts whose send times fall inside one window never exceeds the limit, even for callers that have not woken up yet."""

    def __init__(self, limit: float, what: str = "tokens per minute", clock: Callable[[], float] = time.monotonic):
        self.limit, self.what, self.clock = limit, what, clock
        self.events: deque[tuple[float, float]] = deque()  # (scheduled send time, amount), non-decreasing
        self._lock = threading.Lock()

    def send_time(self, amount: float, now: float) -> float:
        """Earliest send time >= now that fits. Each later time only ever fits better, which is what lets RateLimiter combine two windows."""
        if checked(amount, self.what) > self.limit:
            raise ReservationImpossible(amount, self.limit, self.what)
        t = max(now, self.events[-1][0] if self.events else now)
        while True:
            live = [(ts, n) for ts, n in self.events if ts + 60 > t]  # not `ts > t - 60`: (ts + 60) - 60 can round below ts, and the loop would never end
            if sum(n for _, n in live) + amount <= self.limit:
                return t
            t = live[0][0] + 60  # the oldest event still in the window leaves at this moment; try again from there

    def record(self, send_at: float, amount: float, now: float) -> None:
        while self.events and self.events[0][0] + 60 <= now:
            self.events.popleft()
        self.events.append((send_at, amount))

    def reserve(self, amount: float) -> float:
        with self._lock:
            now = self.clock()
            at = self.send_time(amount, now)
            self.record(at, amount, now)
            return at - now


class RateLimiter:
    def __init__(self, rpm: int, tpm: int, max_concurrency: int = 8, clock=time.monotonic, sleep=asyncio.sleep, headroom: float = 0.8):
        rpm = max(1, int(rpm * headroom))  # stay under the limit: other keys of the account share it
        self.bucket = TokenBucket(rpm, clock=clock)  # spreads requests out per second
        self.rpm_window = SlidingWindow(rpm, "requests per minute", clock)  # and the strict per-minute count
        self.window = SlidingWindow(int(tpm * headroom), "tokens per minute", clock)
        self.sem = asyncio.Semaphore(max_concurrency)
        self.clock, self.sleep, self.waited = clock, sleep, 0.0
        self._lock = threading.Lock()

    def reserve(self, est_tokens: float) -> float:
        """One send time that fits ALL three limits given every reservation already scheduled; each window records that real time.
        Nothing is booked if a limit raises (ReservationImpossible for a request bigger than a whole window, ValueError for negative / NaN)."""
        with self._lock:
            now = self.clock()
            at = now + self.bucket.wait_for(1, now)
            while True:  # a later time never breaks a limit that already fits, so this settles in a few rounds
                after_rpm = self.rpm_window.send_time(1, at)
                after_both = self.window.send_time(est_tokens, after_rpm)
                if after_both == after_rpm:
                    break
                at = after_both
            self.bucket.take(1, after_both)
            self.rpm_window.record(after_both, 1, now)
            self.window.record(after_both, est_tokens, now)
            return after_both - now

    @classmethod
    def for_model(cls, model: str, **kw) -> "RateLimiter":
        lim = LIMITS.get(model) or {}
        return cls(lim.get("rpm") or 600, lim.get("tpm") or 1_000_000, **kw)  # unconfirmed RPM -> conservative default

    @asynccontextmanager
    async def slot(self, est_tokens: int = 1000):
        await self.sem.acquire()
        try:
            wait = self.reserve(est_tokens)  # est_tokens = input estimate + max_tokens: the worst case the TPM counter can be charged
            if wait > 0:
                self.waited += wait
                await self.sleep(wait)
            yield
        finally:
            self.sem.release()


async def main() -> None:
    limiter = RateLimiter.for_model("qwen3.8-flash", max_concurrency=4)
    active = peak = 0

    async def job(i: int):
        nonlocal active, peak
        async with limiter.slot(est_tokens=2000):
            active += 1
            peak = max(peak, active)
            await asyncio.sleep(0.01)
            active -= 1

    await asyncio.gather(*(job(i) for i in range(20)))
    print(f"20개 작업 완료, 동시 실행 최대 {peak}, 제한 대기 {limiter.waited:.2f}s")


if __name__ == "__main__":
    asyncio.run(main())
