"""Reliability: timeouts, SDK retries, our own backoff, error classification and an expensive -> cheap fallback."""
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Callable, TypeVar

import openai

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

T = TypeVar("T")

# Status / error-code table from research/R2_facts.json (checked 2026-12-19).
ADVICE = {
    400: "요청 형식 오류입니다. 같은 요청을 다시 보내도 같은 결과입니다. 파라미터를 고치세요.",
    401: "API 키가 잘못되었습니다. 키와 리전(엔드포인트)이 같은 곳의 것인지 확인하세요.",
    403: "권한/잔액/무료한도 문제입니다. 콘솔에서 결제 상태와 모델 권한을 확인하세요.",
    404: "모델 이름이 없거나 접근 권한이 없습니다. model 값을 확인하세요.",
    429: "호출 한도 초과입니다. 잠시 기다렸다가 지연 시간을 늘려 가며 재시도하세요.",
}


@dataclass(frozen=True)
class Diagnosis:
    status: int | None
    code: str | None
    retryable: bool
    advice: str


def classify_error(exc: BaseException) -> Diagnosis:
    if isinstance(exc, openai.APITimeoutError):
        return Diagnosis(None, "timeout", True, "응답이 늦습니다. timeout 을 늘리거나 thinking_budget 을 줄이세요.")
    if isinstance(exc, openai.APIConnectionError):
        return Diagnosis(None, "connection", True, "네트워크 오류입니다. 잠시 후 재시도하세요.")
    if isinstance(exc, openai.APIStatusError):
        status, code = exc.status_code, exc.code
        if status == 400 and code == "data_inspection_failed":  # content moderation: the same input fails again
            return Diagnosis(status, code, False, "콘텐츠 검열에 걸렸습니다. 입력을 바꾸지 않고 재시도하지 마세요.")
        if status == 429 and code in {"Throttling.AllocationQuota", "insufficient_quota"}:  # tokens per minute
            return Diagnosis(status, code, True, "분당 토큰(TPM) 한도 초과입니다. 한 분 안에 보내는 토큰 수를 줄이거나 한도 상향을 요청하세요.")
        if status == 429 or status >= 500:
            return Diagnosis(status, code, True, ADVICE.get(status, "서버 오류입니다. 백오프로 재시도하세요."))
        return Diagnosis(status, code, False, ADVICE.get(status, f"처리하지 못한 상태 코드 {status}"))
    return Diagnosis(None, None, False, f"예상하지 못한 오류: {type(exc).__name__}")


def call_with_backoff(
    fn: Callable[[], T], *, attempts: int = 4, base: float = 1.0, cap: float = 20.0,
    sleep: Callable[[float], None] = time.sleep, rng: random.Random | None = None,
) -> T:
    """Our own loop for the case where the SDK's `max_retries` is not enough. Only retryable errors are retried.
    Exponential backoff with full jitter: sleep a random time in [0, min(cap, base * 2**n)] so clients don't retry in lockstep."""
    rng = rng or random.Random()
    for n in range(attempts):
        try:
            return fn()
        except Exception as exc:
            if not classify_error(exc).retryable or n == attempts - 1:
                raise
            sleep(rng.uniform(0, min(cap, base * 2**n)))
    raise AssertionError("unreachable")


def with_fallback(primary, fallback):
    """Only infrastructure-type failures switch models. A 401 or 400 would fail on the cheap model too, so it must surface."""
    handled = (openai.APIConnectionError, openai.RateLimitError, openai.InternalServerError)
    return primary.with_fallbacks([fallback], exceptions_to_handle=handled)


def main() -> None:
    try:
        primary = get_chat_model("reasoning", thinking=False, max_retries=1, timeout=30)
        cheap = get_chat_model("cheap", thinking=False, max_retries=1, timeout=30)
    except MissingApiKeyError as e:
        print(e)
        return
    llm = with_fallback(primary, cheap)
    try:
        print(call_with_backoff(lambda: llm.invoke("한 문장으로 자기소개를 해 주세요.")).content)
    except Exception as exc:
        print(classify_error(exc))


if __name__ == "__main__":
    main()
