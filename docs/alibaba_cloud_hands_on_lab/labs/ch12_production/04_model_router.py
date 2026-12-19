"""Chapter 12 · 04 — pick the cheap model first, escalate only when the answer looks weak."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Callable

HARD = re.compile(r"증명|단계별|비교.*분석|전략|설계|코드를 (작성|고쳐)|왜 .*인가|계획")
ROLES = {"cheap": "cheap", "balanced": "chat", "strong": "reasoning"}  # tier -> qwenlab role (qwen3.8-flash / qwen3.7-plus / qwen4-max)


def route(question: str, context_chars: int = 0, needs_tools: bool = False) -> str:
    """Rule-based first pass: free, deterministic and easy to unit-test. Returns a role, not a model id."""
    if HARD.search(question):
        return "strong"
    return "balanced" if needs_tools or context_chars > 20_000 else "cheap"


@dataclass
class CascadeResult:
    answer: str
    role: str
    tried: list[str] = field(default_factory=list)


def cascade(question: str, ask: Callable[[str, str], str], accept: Callable[[str], bool], start: str | None = None) -> CascadeResult:
    """ask(role, question) -> answer. accept(answer) -> bool. Walks cheap → balanced → strong and stops at the first accepted answer.
    The last tier's answer is returned even if rejected, so the caller always gets something."""
    order = list(ROLES)
    tried: list[str] = []
    answer = ""
    for role in order[order.index(start or route(question)):]:
        tried.append(role)
        answer = ask(role, question)
        if accept(answer):
            break
    return CascadeResult(answer, tried[-1], tried)


def default_accept(answer: str) -> bool:
    """Cheap sanity gate: non-empty, not a refusal, not a hedge. Replace with a rubric check (14_eval_harness) for real traffic."""
    return len(answer.strip()) >= 5 and not re.search(r"확인되지 않습니다|모르겠|알 수 없", answer)


def main() -> None:
    from langchain_core.messages import HumanMessage

    from qwenlab.config import MissingApiKeyError
    from qwenlab.models import get_chat_model

    try:
        models = {tier: get_chat_model(role, thinking=False) for tier, role in ROLES.items()}
    except MissingApiKeyError as exc:
        print(exc)
        return
    ask = lambda role, q: str(models[role].invoke([HumanMessage(q)]).content)  # noqa: E731
    for q in ("반품 기간이 며칠인가요?", "배송 정책을 단계별로 비교 분석해 주세요."):
        r = cascade(q, ask, default_accept)
        print(f"{q} → {r.tried} {r.answer[:40]!r}")


if __name__ == "__main__":
    main()
