"""Helpers shared by the chapter 08/09 tests: load numbered scripts by path, build real ChatQwen models on a fake server."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any, Callable

import httpx
from qwenlab.config import load_settings
from qwenlab.fakes import FakeDashScope, mock_transport
from qwenlab.models import get_chat_model

LABS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LABS / "ch09_multiagent"))  # the shared helper usage_trace.py lives next to the scripts
SETTINGS = load_settings({"DASHSCOPE_API_KEY": "test-key"})


def load_script(rel: str):
    """Scripts are named like 03_react_from_scratch.py, which `import` cannot reach: load them by path."""
    path = LABS / rel
    name = "lab0809_" + rel.replace("/", "_").removesuffix(".py").replace("-", "_")
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def fake_llm(responder: Callable[[dict], dict] | None = None, role: str = "chat", **kwargs: Any):
    fake = FakeDashScope(responder=responder)
    client, aclient = fake.clients()
    return get_chat_model(role, settings=SETTINGS, http_client=client, http_async_client=aclient, **kwargs), fake


def llm_on(handler: Callable[[httpx.Request], httpx.Response], role: str = "chat", **kwargs: Any):
    client, aclient = mock_transport(handler)
    return get_chat_model(role, settings=SETTINGS, http_client=client, http_async_client=aclient, **kwargs)
