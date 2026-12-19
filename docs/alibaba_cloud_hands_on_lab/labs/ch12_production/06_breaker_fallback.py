"""Chapter 12 · 06 — circuit breaker + model fallback chain (qwen4-max → qwen3.7-plus → qwen3.8-flash)."""
from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from importlib import import_module
from typing import Callable

retry = import_module("05_retry_backoff")

CHAIN = ("qwen4-max", "qwen3.7-plus", "qwen3.8-flash")


class CircuitOpen(RuntimeError):
    pass


class AllModelsFailed(RuntimeError):
    def __init__(self, causes: dict[str, str]):
        super().__init__(f"all models failed: {causes}")
        self.causes = causes


class CircuitBreaker:
    """closed → (N failures) → open → (after reset_after s) → half-open → one probe → closed | open.
    Every probe must end in success(), failure(), trip() or release(); otherwise `probing` stays True and the model is never tried again."""

    def __init__(self, threshold: int = 3, reset_after: float = 30.0, clock: Callable[[], float] = time.monotonic):
        self.threshold, self.reset_after, self.clock = threshold, reset_after, clock
        self.failures, self.opened_at, self.probing = 0, None, False
        self._lock = threading.Lock()

    @property
    def state(self) -> str:
        if self.opened_at is None:
            return "closed"
        return "half_open" if self.clock() - self.opened_at >= self.reset_after else "open"

    def allow(self) -> bool:
        with self._lock:
            if self.state == "closed":
                return True
            if self.state == "half_open" and not self.probing:
                self.probing = True  # exactly one request probes the model
                return True
            return False

    def release(self) -> None:
        """The probe ended without evidence either way (e.g. a 400 or 401 that is our fault): stay half-open and let the next request probe."""
        self.probing = False

    def success(self) -> None:
        self.failures, self.opened_at, self.probing = 0, None, False

    def trip(self) -> None:
        self.opened_at, self.probing = self.clock(), False

    def failure(self) -> None:
        self.failures += 1
        self.probing = False
        if self.failures >= self.threshold or self.opened_at is not None:
            self.opened_at = self.clock()


@dataclass
class FallbackResult:
    message: object
    model: str
    degraded: bool
    trail: list[str] = field(default_factory=list)


class FallbackChain:
    """call(model_id, messages) -> AIMessage. Only transient failures walk down the chain; 401/400/403 stop immediately."""

    def __init__(self, call: Callable[[str, object], object], chain=CHAIN, policy: retry.RetryPolicy | None = None,
                 breakers: dict[str, CircuitBreaker] | None = None, sleep=time.sleep, rng=None):
        self.call, self.chain = call, tuple(chain)
        self.policy = policy or retry.RetryPolicy(max_attempts=2, max_total_wait=10)
        self.breakers = breakers or {m: CircuitBreaker() for m in self.chain}
        self.sleep, self.rng = sleep, rng

    def invoke(self, messages) -> FallbackResult:
        causes: dict[str, str] = {}
        trail: list[str] = []
        for model in self.chain:
            breaker = self.breakers[model]
            if not breaker.allow():
                causes[model] = "circuit open"
                trail.append(f"{model}: skipped (circuit open)")
                continue
            try:
                kwargs = {"sleep": self.sleep, **({"rng": self.rng} if self.rng else {})}
                msg = retry.call_with_retry(lambda m=model: self.call(m, messages), self.policy, **kwargs)
            except BaseException as exc:  # noqa: BLE001 - including cancellation: a probe that never reports would block the model for good
                verdict = retry.classify(exc)
                if verdict.action == "fatal" or not isinstance(exc, Exception):
                    breaker.release()
                    raise  # a bad key or bad request fails the same way on every model
                breaker.failure() if verdict.action == "retry" else breaker.trip()  # a retired model will not come back in 30 s
                causes[model] = verdict.reason
                trail.append(f"{model}: {verdict.reason}")
                continue
            breaker.success()
            trail.append(f"{model}: ok")
            return FallbackResult(msg, model, degraded=model != self.chain[0], trail=trail)
        raise AllModelsFailed(causes)


def main() -> None:
    from qwenlab.config import MissingApiKeyError
    from qwenlab.models import get_chat_model

    try:
        llms = {m: get_chat_model("chat", model=m, max_retries=0) for m in CHAIN}
    except MissingApiKeyError as exc:
        print(exc)
        return
    result = FallbackChain(lambda m, msgs: llms[m].invoke(msgs)).invoke("한 문장으로 인사해 주세요.")
    print(result.model, "(대체 모델)" if result.degraded else "", result.trail, result.message.content)


if __name__ == "__main__":
    main()
