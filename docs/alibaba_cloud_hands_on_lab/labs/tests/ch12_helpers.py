"""Shared helpers for the chapter-12 tests (not a test module)."""
from __future__ import annotations

import json
import os
import sys
from importlib import import_module
from pathlib import Path
from typing import Callable

import httpx
from langchain_core.messages import AIMessage

from qwenlab.fakes import FakeDashScope, ScriptedChatModel, mock_transport

SCRIPTS = Path(os.environ.get("CH12_SCRIPTS") or Path(__file__).resolve().parents[1] / "ch12_production")  # CH12_SCRIPTS: run the tests against another copy of the scripts


def load(name: str):
    """Import a numeric-prefixed lab script, e.g. load('01_usage_tracker')."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return import_module(name)


def ai(text: str, inp: int = 100, out: int = 50, *, reasoning: int = 0, cached: int = 0, model: str = "qwen3.8-flash") -> AIMessage:
    """An AIMessage with usage_metadata and a model name, as ChatQwen would produce it."""
    usage: dict = {"input_tokens": inp, "output_tokens": out, "total_tokens": inp + out}
    if reasoning:
        usage["output_token_details"] = {"reasoning": reasoning}
    if cached:
        usage["input_token_details"] = {"cache_read": cached}
    return AIMessage(content=text, usage_metadata=usage, response_metadata={"model_name": model})


class FlakyDashScope:
    """FakeDashScope behind a script of failures. Each script item is consumed by one request:
    int or (status, code) -> that HTTP error (429 adds Retry-After if `retry_after` is set), 'timeout' -> httpx.ReadTimeout,
    callable(httpx.Response) -> may rewrite the successful response (e.g. patch usage), None -> pass through."""

    def __init__(self, script: list, *, retry_after: str | None = None, error_code: str = "Throttling.RateQuota", **fake_kwargs):
        self.inner = FakeDashScope(**fake_kwargs)
        self.script = list(script)
        self.retry_after = retry_after
        self.error_code = error_code
        self.attempts = 0
        self.models_seen: list[str] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.attempts += 1
        try:
            self.models_seen.append(json.loads(request.content).get("model", ""))
        except Exception:  # noqa: BLE001
            pass
        step = self.script.pop(0) if self.script else None
        if step == "timeout":
            raise httpx.ReadTimeout("simulated timeout", request=request)
        if isinstance(step, (int, tuple)):
            status, code = step if isinstance(step, tuple) else (step, self.error_code if step == 429 else "InternalError")
            headers = {"retry-after": self.retry_after} if self.retry_after and status == 429 else {}
            return httpx.Response(status, headers=headers, json={"error": {"code": code, "message": f"simulated {status}", "type": code}})
        resp = self.inner(request)
        return step(resp) if callable(step) else resp

    def clients(self):
        return mock_transport(self)


def patch_usage(**usage) -> Callable[[httpx.Response], httpx.Response]:
    """Rewrite usage in a non-stream FakeDashScope response, e.g. patch_usage(prompt_tokens=3000, completion_tokens=500)."""
    def fn(resp: httpx.Response) -> httpx.Response:
        data = json.loads(resp.content)
        data["usage"].update(usage)
        return httpx.Response(resp.status_code, json=data)
    return fn


def _sse_events(resp: httpx.Response) -> list[str]:
    return [e for e in resp.content.decode().split("\n\n") if e]


def truncate_stream(keep_events: int = 3) -> Callable[[httpx.Response], httpx.Response]:
    """A stream that stops cleanly after `keep_events` SSE events: no finish_reason chunk and no [DONE]."""
    def fn(resp: httpx.Response) -> httpx.Response:
        text = "".join(e + "\n\n" for e in _sse_events(resp)[:keep_events])
        return httpx.Response(200, content=text.encode(), headers=resp.headers)
    return fn


class _Broken(httpx.SyncByteStream):
    def __init__(self, prefix: bytes):
        self.prefix = prefix

    def __iter__(self):
        yield self.prefix
        raise httpx.ReadError("connection reset by peer")


def break_stream(keep_events: int = 3) -> Callable[[httpx.Response], httpx.Response]:
    """A stream whose connection drops after `keep_events` SSE events (httpx.ReadError mid-body)."""
    def fn(resp: httpx.Response) -> httpx.Response:
        text = "".join(e + "\n\n" for e in _sse_events(resp)[:keep_events])
        return httpx.Response(200, stream=_Broken(text.encode()), headers={"content-type": "text/event-stream"})
    return fn


def scripted_service_app():
    """`uvicorn ch12_helpers:scripted_service_app --factory`: the real service app with a scripted model, for the SIGTERM tests against a subprocess."""
    return load("17_service").create_app(ScriptedChatModel(responses=[ai("서버 응답")], repeat_last=True))
