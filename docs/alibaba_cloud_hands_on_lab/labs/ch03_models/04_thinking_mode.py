"""Thinking mode: switch it on, read reasoning_content, split reasoning from answer while streaming, count the cost."""
from __future__ import annotations

from collections.abc import Callable, Iterator
from dataclasses import dataclass

from langchain_core.messages import AIMessage, AIMessageChunk

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

# USD per 1M tokens (input, output), first price tier. Copied from research/R2_facts.json, checked 2026-12-19.
# Thinking tokens are billed as output tokens at the same price (a test compares this table with the JSON file).
PRICES_USD_PER_M: dict[str, tuple[float, float]] = {
    "qwen3.7-plus": (0.4, 1.6),
    "qwen3.8-flash": (0.15, 0.47),
    "qwen4-max": (1.5, 4.5),
    "qwen3-coder-flash": (0.3, 1.5),
    "qwen-vl-ocr": (0.07, 0.16),
}


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int  # includes the reasoning tokens
    reasoning_tokens: int

    @property
    def answer_tokens(self) -> int:
        return self.output_tokens - self.reasoning_tokens


@dataclass(frozen=True)
class ThinkingResult:
    reasoning: str
    answer: str
    usage: Usage
    cost_usd: float


def usage_of(msg: AIMessage | AIMessageChunk) -> Usage:
    u = msg.usage_metadata or {}
    return Usage(u.get("input_tokens", 0), u.get("output_tokens", 0), (u.get("output_token_details") or {}).get("reasoning", 0))


def estimate_cost_usd(model: str, usage: Usage) -> float:
    price_in, price_out = PRICES_USD_PER_M[model]
    return (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1_000_000


def require_answer(msg: AIMessage | AIMessageChunk) -> None:
    """A thinking model can spend the whole token limit on reasoning: HTTP 200, empty content, finish_reason=length."""
    if not msg.content and msg.response_metadata.get("finish_reason") == "length":
        raise RuntimeError("사고에 토큰을 모두 써서 답이 비었습니다. thinking_budget 을 낮추거나 max_completion_tokens 를 올리세요.")


def pieces(chunk: AIMessageChunk) -> Iterator[tuple[str, str]]:
    """One stream chunk carries reasoning text OR answer text: route them to two panes in a chat UI."""
    if reasoning := chunk.additional_kwargs.get("reasoning_content"):
        yield "reasoning", reasoning
    if chunk.content:
        yield "answer", chunk.content


def think(llm, prompt: str, on_piece: Callable[[str, str], None] | None = None) -> ThinkingResult:
    """Thinking is always streamed. Summing the chunks gives the full message, including the usage on the last one."""
    total: AIMessageChunk | None = None
    for chunk in llm.stream(prompt):
        total = chunk if total is None else total + chunk
        for kind, text in pieces(chunk):
            if on_piece:
                on_piece(kind, text)
    if total is None:
        raise RuntimeError("empty stream")
    require_answer(total)
    usage = usage_of(total)
    return ThinkingResult(total.additional_kwargs.get("reasoning_content", ""), total.content, usage, estimate_cost_usd(llm.model_name, usage))


def main() -> None:
    question = "한 변이 7cm인 정육면체의 겉넓이와 부피를 구하고, 풀이 과정을 간단히 설명해 주세요."
    try:
        fast = get_chat_model("chat", thinking=False)
        deep = get_chat_model("chat", thinking=True, thinking_budget=1024)
    except MissingApiKeyError as e:
        print(e)
        return
    plain = fast.invoke(question)
    print("사고 끔 :", plain.content, "| 비용 $%.6f" % estimate_cost_usd(fast.model_name, usage_of(plain)))
    res = think(deep, question, on_piece=lambda kind, text: print(("🧠 " if kind == "reasoning" else "💬 ") + text, end="", flush=True))
    print(f"\n사고 켬 : 사고 토큰 {res.usage.reasoning_tokens}, 답변 토큰 {res.usage.answer_tokens}, 비용 ${res.cost_usd:.6f}")


if __name__ == "__main__":
    main()
