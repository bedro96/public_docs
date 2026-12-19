"""Helpers shared by the chapter 03/04 tests: load numbered scripts, build models on top of fake servers."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from typing import Any, Callable

import httpx

from qwenlab.config import load_settings
from qwenlab.fakes import FakeDashScope, mock_transport
from qwenlab.models import get_chat_model

LABS = Path(__file__).resolve().parents[1]
SETTINGS = load_settings({"DASHSCOPE_API_KEY": "test-key"})


def load_script(rel: str):
    """Scripts are named like 04_thinking_mode.py, which `import` cannot reach: load them by path."""
    path = LABS / rel
    name = "lab_" + rel.replace("/", "_").removesuffix(".py").replace("-", "_")
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fake_llm(responder: Callable[[dict], dict] | None = None, role: str = "chat", **kwargs: Any):
    fake = FakeDashScope(responder=responder)
    c, ac = fake.clients()
    return get_chat_model(role, settings=SETTINGS, http_client=c, http_async_client=ac, **kwargs), fake


def llm_on(handler: Callable[[httpx.Request], httpx.Response], role: str = "chat", **kwargs: Any):
    c, ac = mock_transport(handler)
    return get_chat_model(role, settings=SETTINGS, http_client=c, http_async_client=ac, **kwargs)


def sse(chunks: list[dict]) -> httpx.Response:
    text = "".join(f"data: {json.dumps(c, ensure_ascii=False)}\n\n" for c in chunks) + "data: [DONE]\n\n"
    return httpx.Response(200, content=text.encode(), headers={"content-type": "text/event-stream"})


def scripted_server(
    content: str = "답변", reasoning: str | None = None, usage: dict | None = None, finish: str = "stop"
) -> Callable[[httpx.Request], httpx.Response]:
    """A server that reports real-looking usage (including reasoning tokens) and any finish_reason."""
    usage = usage or {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        base = {"id": "x", "created": 1, "model": body["model"]}
        if body.get("stream"):
            deltas: list[dict] = [{"role": "assistant", "content": ""}]
            if reasoning:
                deltas.append({"reasoning_content": reasoning})
            deltas.append({"content": content})
            chunks = [{**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": d}]} for d in deltas]
            chunks.append({**base, "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {}, "finish_reason": finish}]})
            chunks.append({**base, "object": "chat.completion.chunk", "choices": [], "usage": usage})
            return sse(chunks)
        message: dict[str, Any] = {"role": "assistant", "content": content}
        if reasoning:
            message["reasoning_content"] = reasoning
        return httpx.Response(200, json={**base, "object": "chat.completion", "usage": usage,
                                         "choices": [{"index": 0, "message": message, "finish_reason": finish}]})

    return handler


def error_response(status: int, code: str, message: str = "boom", headers: dict | None = None) -> httpx.Response:
    return httpx.Response(status, headers=headers or {}, json={"error": {"code": code, "message": message, "type": code, "param": None}})
