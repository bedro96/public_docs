"""Test doubles. Nothing here talks to the network, and nothing here is needed to run the scripts against Qwen.

* ScriptedChatModel  - a LangChain chat model that replays scripted answers (for graphs/agents).
* FakeEmbeddings     - deterministic character-bigram vectors, so Korean retrieval tests are meaningful.
* FakeDashScope      - an httpx.MockTransport handler that mimics the OpenAI-compatible Model Studio endpoints
                       (chat incl. SSE + reasoning_content + tool_calls, embeddings with the 10-input limit, rerank).
                       Use it to run the REAL ChatQwen / OpenAIEmbeddings / QwenReranker and assert the request shape.
The responses are modelled on Alibaba's public docs and library behaviour; they are NOT recordings of the live service.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Callable, Iterator, Sequence
from typing import Any

import httpx
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.embeddings import Embeddings
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult
from langchain_core.runnables import RunnableLambda
from pydantic import BaseModel, PrivateAttr

__all__ = ["ScriptedChatModel", "tool_call_message", "FakeEmbeddings", "FakeDashScope", "mock_transport"]


def tool_call_message(name: str, args: dict[str, Any], call_id: str | None = None, content: str = "") -> AIMessage:
    return AIMessage(content=content, tool_calls=[{"name": name, "args": args, "id": call_id or f"call_{name}", "type": "tool_call"}])


Scripted = str | AIMessage | dict | BaseModel | Callable[[list[BaseMessage]], Any]


class ScriptedChatModel(BaseChatModel):
    """Replays `responses` in order. A response is a str, an AIMessage (use tool_call_message), a dict/BaseModel
    (consumed by with_structured_output), or a callable(messages) returning any of those."""

    responses: list[Any]
    repeat_last: bool = False
    _i: int = PrivateAttr(default=0)
    _calls: list[list[BaseMessage]] = PrivateAttr(default_factory=list)
    _tools: list[Any] = PrivateAttr(default_factory=list)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    @property
    def calls(self) -> list[list[BaseMessage]]:
        return self._calls

    @property
    def bound_tools(self) -> list[Any]:
        return self._tools

    def _next(self, messages: list[BaseMessage]) -> Any:
        self._calls.append(list(messages))
        if self._i >= len(self.responses):
            if self.repeat_last and self.responses:
                item = self.responses[-1]
            else:
                raise IndexError(f"ScriptedChatModel ran out of responses after {self._i} calls")
        else:
            item = self.responses[self._i]
            self._i += 1
        return item(messages) if callable(item) and not isinstance(item, (BaseModel, type)) else item

    def _generate(self, messages, stop=None, run_manager: CallbackManagerForLLMRun | None = None, **kwargs) -> ChatResult:
        item = self._next(messages)
        msg = item if isinstance(item, AIMessage) else AIMessage(content=item if isinstance(item, str) else json.dumps(_plain(item), ensure_ascii=False))
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def _stream(self, messages, stop=None, run_manager=None, **kwargs) -> Iterator[ChatGenerationChunk]:
        msg = self._generate(messages, stop, run_manager, **kwargs).generations[0].message
        text = msg.content if isinstance(msg.content, str) else ""
        pieces = re.findall(r"\S+\s*", text) or [text]
        for k, piece in enumerate(pieces):
            last = k == len(pieces) - 1
            chunk = AIMessageChunk(content=piece, tool_call_chunks=[
                {"name": tc["name"], "args": json.dumps(tc["args"]), "id": tc["id"], "index": j}
                for j, tc in enumerate(msg.tool_calls)] if last else [])
            yield ChatGenerationChunk(message=chunk)

    def bind_tools(self, tools, *, tool_choice=None, **kwargs):
        self._tools = list(tools)
        return self

    def with_structured_output(self, schema, **kwargs):
        def parse(messages) -> Any:
            item = self._next(self._convert_input(messages).to_messages())  # str / list / PromptValue -> messages
            if isinstance(item, AIMessage):
                item = json.loads(item.content)
            elif isinstance(item, str):
                item = json.loads(item)
            if isinstance(schema, type) and issubclass(schema, BaseModel):
                return item if isinstance(item, schema) else schema.model_validate(_plain(item))
            return _plain(item)
        return RunnableLambda(parse)


def _plain(x: Any) -> Any:
    return x.model_dump() if isinstance(x, BaseModel) else x


# ---------------------------------------------------------------- embeddings

def _bigram_vector(text: str, dim: int) -> list[float]:
    t = re.sub(r"\s+", " ", text.lower())
    grams = [t[i : i + 2] for i in range(max(len(t) - 1, 1))] + list(t)
    vec = [0.0] * dim
    for g in grams:
        h = int.from_bytes(hashlib.md5(g.encode()).digest()[:4], "big")
        vec[h % dim] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


class FakeEmbeddings(Embeddings):
    """Character-bigram hashing. Texts that share words/syllables are close; good enough to test retrieval logic."""

    def __init__(self, dim: int = 256):
        self.dim = dim

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [_bigram_vector(t, self.dim) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return _bigram_vector(text, self.dim)


# ---------------------------------------------------------------- HTTP mock

def mock_transport(handler: Callable[[httpx.Request], httpx.Response]) -> tuple[httpx.Client, httpx.AsyncClient]:
    return httpx.Client(transport=httpx.MockTransport(handler)), httpx.AsyncClient(transport=httpx.MockTransport(handler))


def _error(status: int, code: str, message: str) -> httpx.Response:
    return httpx.Response(status, json={"error": {"code": code, "message": message, "type": code, "param": None}})


class FakeDashScope:
    """Mimics the OpenAI-compatible Model Studio endpoints. `responder(body) -> dict` customises chat answers:
    {"content": str, "reasoning": str, "tool_calls": [{"name","arguments"(str|dict)}]}. Default answers "OK"."""

    def __init__(self, api_key: str = "test-key", responder: Callable[[dict], dict] | None = None,
                 embed_batch_limit: int = 10, dim: int = 1024):
        self.api_key = api_key
        self.responder = responder or (lambda body: {"content": "OK"})
        self.embed_batch_limit = embed_batch_limit
        self.dim = dim
        self.requests: list[dict[str, Any]] = []

    # ---- convenience
    def clients(self) -> tuple[httpx.Client, httpx.AsyncClient]:
        return mock_transport(self)

    def chat_bodies(self) -> list[dict]:
        return [r["json"] for r in self.requests if r["path"].endswith("/chat/completions")]

    # ---- transport
    def __call__(self, request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content) if request.content else {}
        path = request.url.path
        self.requests.append({"path": path, "headers": dict(request.headers), "json": body})
        if request.headers.get("authorization") != f"Bearer {self.api_key}":
            return _error(401, "invalid_api_key", "Incorrect API key provided.")
        if path.endswith("/chat/completions"):
            return self._chat(body)
        if path.endswith("/embeddings"):
            return self._embeddings(body)
        if path.endswith("/reranks"):
            return self._rerank(body)
        return _error(404, "not_found", f"no such path {path}")

    def _chat(self, body: dict) -> httpx.Response:
        out = self.responder(body)
        content, reasoning = out.get("content", ""), out.get("reasoning")
        calls = [{"index": i, "id": f"call_{i}", "type": "function",
                  "function": {"name": c["name"], "arguments": c["arguments"] if isinstance(c["arguments"], str) else json.dumps(c["arguments"], ensure_ascii=False)}}
                 for i, c in enumerate(out.get("tool_calls", []))]
        usage = {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20}
        base = {"id": "chatcmpl-fake", "object": "chat.completion", "created": 1, "model": body.get("model", "")}
        if body.get("stream"):
            deltas: list[dict] = [{"role": "assistant", "content": ""}]
            if reasoning:
                deltas += [{"reasoning_content": w} for w in reasoning.split(" ")]
            deltas += [{"content": w} for w in re.findall(r"\S+\s*", content)]
            if calls:
                deltas.append({"tool_calls": calls})
            chunks = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": d}]} for d in deltas]
            chunks.append({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": "tool_calls" if calls else "stop"}]})
            if (body.get("stream_options") or {}).get("include_usage"):
                chunks.append({**base, "object": "chat.completion.chunk", "choices": [], "usage": usage})
            text = "".join(f"data: {json.dumps(c, ensure_ascii=False)}\n\n" for c in chunks) + "data: [DONE]\n\n"
            return httpx.Response(200, content=text.encode(), headers={"content-type": "text/event-stream"})
        message: dict[str, Any] = {"role": "assistant", "content": content}
        if reasoning:
            message["reasoning_content"] = reasoning
        if calls:
            message["tool_calls"] = calls
        return httpx.Response(200, json={**base, "choices": [{"index": 0, "message": message, "finish_reason": "tool_calls" if calls else "stop"}], "usage": usage})

    def _embeddings(self, body: dict) -> httpx.Response:
        inputs = body.get("input")
        if isinstance(inputs, str):
            inputs = [inputs]
        if not isinstance(inputs, list) or not all(isinstance(x, str) for x in inputs):
            return _error(400, "invalid_parameter_error", "contents is neither str nor list of str.")
        if len(inputs) > self.embed_batch_limit:
            return _error(400, "invalid_parameter_error", f"batch size is invalid, it should not be larger than {self.embed_batch_limit}.")
        data = [{"object": "embedding", "index": i, "embedding": _bigram_vector(t, self.dim)} for i, t in enumerate(inputs)]
        return httpx.Response(200, json={"object": "list", "model": body.get("model", ""), "data": data, "usage": {"prompt_tokens": 5, "total_tokens": 5}})

    def _rerank(self, body: dict) -> httpx.Response:
        q = set(_bigram_vector(body["query"], 512))
        qv = _bigram_vector(body["query"], 512)
        scored = []
        for i, d in enumerate(body["documents"]):
            dv = _bigram_vector(d, 512)
            scored.append((i, sum(a * b for a, b in zip(qv, dv))))
        scored.sort(key=lambda x: -x[1])
        top = scored[: body.get("top_n") or len(scored)]
        return httpx.Response(200, json={"object": "list", "results": [{"index": i, "relevance_score": round(s, 4)} for i, s in top], "usage": {"total_tokens": 7}})
