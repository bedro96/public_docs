"""Streaming events, a token/cost callback and an in-memory LLM cache."""
from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

from langchain_core.caches import InMemoryCache
from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.output_parsers import StrOutputParser
from langchain_core.outputs import LLMResult
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable

from qwenlab.config import MissingApiKeyError
from qwenlab.models import get_chat_model

# USD per 1M tokens (input, output), research/R2_facts.json, checked 2026-12-19. A test compares them with the JSON.
PRICES = {"qwen3.7-plus": (0.4, 1.6), "qwen3.8-flash": (0.15, 0.47)}


class CostTracker(BaseCallbackHandler):
    """Add this to `config={"callbacks": [tracker]}` and every model call in the chain or agent reports its usage."""

    def __init__(self) -> None:
        self.tokens: dict[str, list[int]] = defaultdict(lambda: [0, 0])  # model -> [input, output]
        self.calls = 0
        self._seen: set[str | None] = set()

    def on_llm_end(self, response: LLMResult, **kwargs: Any) -> None:
        for generations in response.generations:
            for gen in generations:
                msg = getattr(gen, "message", None)
                usage = getattr(msg, "usage_metadata", None)
                if not usage or msg.id in self._seen:  # a cache hit replays the old message (same id): do not bill it twice
                    continue
                self._seen.add(msg.id)
                model = msg.response_metadata.get("model_name", "?")
                self.tokens[model][0] += usage["input_tokens"]
                self.tokens[model][1] += usage["output_tokens"]
                self.calls += 1

    @property
    def cost_usd(self) -> float:
        return sum((i * PRICES[m][0] + o * PRICES[m][1]) / 1_000_000 for m, (i, o) in self.tokens.items())


def build_chain(llm) -> Runnable:
    return ChatPromptTemplate.from_messages([("system", "존댓말로 한 문장으로 답합니다."), ("human", "{question}")]) | llm | StrOutputParser()


async def stream_events(chain: Runnable, question: str) -> tuple[list[str], list[str]]:
    """astream_events yields typed events from every step; keep the token events of the chat model only."""
    tokens: list[str] = []
    steps: list[str] = []
    async for event in chain.astream_events({"question": question}, version="v2"):
        if event["event"] == "on_chat_model_stream" and event["data"]["chunk"].content:
            tokens.append(event["data"]["chunk"].content)
        elif event["event"] == "on_chain_end" and event["name"]:
            steps.append(event["name"])
    return tokens, steps


def cached_model(**kwargs: Any):
    """`cache=` on the model instance keeps the cache local (set_llm_cache would be global). Key = prompt + model params."""
    return get_chat_model("cheap", thinking=False, temperature=0.0, cache=InMemoryCache(), **kwargs)


def context_cache_agent(llm, tools):
    """signature-only: provider-side context cache (server-side prefix cache, billed differently). Not run in this lab."""
    from langchain.agents import create_agent
    from langchain_qwq.middleware import DashScopeContextCacheMiddleware

    return create_agent(llm, tools, middleware=[DashScopeContextCacheMiddleware()])


def main() -> None:
    try:
        llm = cached_model()
    except MissingApiKeyError as e:
        print(e)
        return
    tracker, chain = CostTracker(), build_chain(llm)
    tokens, steps = asyncio.run(stream_events(chain, "서울의 대표적인 봄 축제를 하나만 알려 주세요."))
    print("스트림:", "".join(tokens), "| 단계:", steps)
    for _ in range(2):  # the second identical call is answered from the cache: no request, and the tracker does not count it
        chain.invoke({"question": "한국의 수도는 어디인가요?"}, config={"callbacks": [tracker]})
    print(f"호출 {tracker.calls}회, 토큰 {dict(tracker.tokens)}, 비용 ${tracker.cost_usd:.6f}")


if __name__ == "__main__":
    main()
