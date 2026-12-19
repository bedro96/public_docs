"""Deterministic stand-ins for chat models - used by offline tests and by lg10 (diagrams need no network).

`ScriptedChatModel(responder=fn)`: fn(messages) -> AIMessage. Because fn looks at the messages (not a counter),
the same fake can be reused across runs/threads. It supports bind_tools (no-op), word-by-word streaming and
with_structured_output (responder returns JSON text that is parsed into the schema).
`get_llm(responder)` returns live GPT-6 Astra when FOUNDRY_OPENAI_BASE_URL is set, else the scripted fake.
"""

import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable, Iterator

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # make samples/common.py importable from lg/*.py

from langchain_core.callbacks import CallbackManagerForLLMRun  # noqa: E402
from langchain_core.language_models.chat_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult  # noqa: E402
from langchain_core.runnables import RunnableLambda  # noqa: E402


def ai(content: str = "", *calls: tuple[str, dict]) -> AIMessage:
    """AIMessage helper: ai('hi') or ai('', ('add', {'a': 1, 'b': 2}))."""
    tool_calls = [{"name": n, "args": a, "id": f"call_{i}", "type": "tool_call"} for i, (n, a) in enumerate(calls)]
    return AIMessage(content=content, tool_calls=tool_calls)


class ScriptedChatModel(BaseChatModel):
    responder: Callable[[list[BaseMessage]], AIMessage]

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def bind_tools(self, tools: Any, **kwargs: Any) -> "ScriptedChatModel":
        return self  # tools are ignored: the responder decides when to "call" them

    def with_structured_output(self, schema: Any, **kwargs: Any) -> RunnableLambda:
        return RunnableLambda(lambda x: schema(**json.loads(self.responder(self._convert_input(x).to_messages()).text)))

    def _generate(self, messages: list[BaseMessage], stop: list[str] | None = None,
                  run_manager: CallbackManagerForLLMRun | None = None, **kwargs: Any) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=self.responder(messages))])

    def _stream(self, messages: list[BaseMessage], stop: list[str] | None = None,
                run_manager: CallbackManagerForLLMRun | None = None, **kwargs: Any) -> Iterator[ChatGenerationChunk]:
        msg = self.responder(messages)
        if msg.tool_calls:  # tool calls are emitted as a single chunk
            yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_calls=msg.tool_calls))
            return
        for token in re.findall(r"\S+\s*", msg.text):
            if run_manager:
                run_manager.on_llm_new_token(token)
            yield ChatGenerationChunk(message=AIMessageChunk(content=token))


def live() -> bool:
    return bool(os.environ.get("FOUNDRY_OPENAI_BASE_URL"))


def get_llm(responder: Callable[[list[BaseMessage]], AIMessage] | None = None, **kwargs: Any) -> tuple[Any, str]:
    """(model, label): live GPT-6 Astra if FOUNDRY_OPENAI_BASE_URL is set, else a scripted fake (needs `responder`)."""
    if live():
        from common import astra

        return astra(**kwargs), "LIVE gpt-6-astra (Foundry, Responses API)"
    if responder is None:
        raise RuntimeError("Set FOUNDRY_OPENAI_BASE_URL (see samples/.env.example) to run this live")
    return ScriptedChatModel(responder=responder), "MOCK scripted model (set FOUNDRY_OPENAI_BASE_URL for live)"
